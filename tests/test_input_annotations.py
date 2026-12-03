"""Annotated input adapters expose BaseModel while retaining generated schemas."""

from typing import Annotated, assert_type
from uuid import UUID

import pytest
from pydantic import BaseModel, ValidationError

from arcanus import Create, Update
from tests.test_partial_models import DataclassFields, ModelFields


class ModelPayload(BaseModel):
    create: Annotated[BaseModel, Create(ModelFields)]
    update: Annotated[BaseModel, Update(ModelFields)]


class DataclassPayload(BaseModel):
    create: Annotated[BaseModel, Create(DataclassFields)]
    update: Annotated[BaseModel, Update(DataclassFields)]


@pytest.mark.parametrize(
    ("payload_schema", "fields_schema"),
    [(ModelPayload, ModelFields), (DataclassPayload, DataclassFields)],
)
def test_partial_models_are_usable_as_annotations(
    payload_schema: type[ModelPayload | DataclassPayload],
    fields_schema: type[ModelFields | DataclassFields],
) -> None:
    value = UUID("019a78e8-8b7e-7000-8000-000000000001")
    payload = payload_schema.model_validate(
        {"create": {"run_id": str(value)}, "update": {"count": 2}}
    )
    assert_type(payload.create, BaseModel)
    assert_type(payload.update, BaseModel)
    assert type(payload.create) is fields_schema.Create
    assert type(payload.update) is fields_schema.Update
    assert payload.create.model_dump(exclude_unset=True) == {"run_id": value}
    assert payload.update.model_dump(exclude_unset=True) == {"count": 2}
    assert payload_schema.model_validate_json(payload.model_dump_json()) == payload
    reused = payload_schema.model_validate(
        {"create": payload.create, "update": payload.update}
    )
    assert reused.create is payload.create
    assert reused.update is payload.update
    assert fields_schema.Create is fields_schema.Create
    assert fields_schema.Update is fields_schema.Update
    schema = payload_schema.model_json_schema()
    for generated in (fields_schema.Create, fields_schema.Update):
        assert schema["$defs"][generated.__name__] == generated.model_json_schema()
    assert schema["properties"]["update"] == {
        "$ref": f"#/$defs/{fields_schema.__name__}Update"
    }
    with pytest.raises(ValidationError, match="run_id"):
        payload_schema.model_validate({"create": {}, "update": {}})
    with pytest.raises(ValidationError, match="greater than 0"):
        payload_schema.model_validate(
            {"create": {"run_id": str(value)}, "update": {"count": 0}}
        )


@pytest.mark.parametrize("annotation", [Create(ModelFields), Update(ModelFields)])
def test_partial_annotations_require_basemodel(annotation: Create | Update) -> None:
    with pytest.raises(TypeError, match="must annotate BaseModel"):

        class StringPayload(BaseModel):
            value: Annotated[str, annotation]

    with pytest.raises(TypeError, match="must annotate BaseModel"):

        class TransmuterPayload(BaseModel):
            value: Annotated[ModelFields, annotation]
