from __future__ import annotations

from typing import Annotated
from uuid import UUID, uuid4

import pytest
from pydantic import UUID7, BaseModel, Field, ValidationError

from arcanus import BaseTransmuter, Transmuter
from arcanus.dataclass import dataclass


class ModelFields(BaseTransmuter):
    run_id: UUID7
    optional_run_id: UUID7 | None = None
    count: Annotated[int, Field(gt=0)] = 1


@dataclass
class DataclassFields(Transmuter):
    run_id: UUID7
    optional_run_id: UUID7 | None = None
    count: Annotated[int, Field(gt=0)] = 1


class ModelPayload(BaseModel):
    create: ModelFields.Create
    update: ModelFields.Update


class DataclassPayload(BaseModel):
    create: DataclassFields.Create
    update: DataclassFields.Update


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
    assert type(payload.create) is fields_schema.Create
    assert type(payload.update) is fields_schema.Update
    assert payload.create.model_dump(exclude_unset=True) == {"run_id": value}
    assert payload.update.model_dump(exclude_unset=True) == {"count": 2}
    assert fields_schema.Create is fields_schema.Create
    assert fields_schema.Update is fields_schema.Update
    assert payload_schema.model_json_schema()["properties"]["update"] == {
        "$ref": f"#/$defs/{fields_schema.__name__}Update"
    }
    with pytest.raises(ValidationError, match="run_id"):
        payload_schema.model_validate({"create": {}, "update": {}})
    with pytest.raises(ValidationError, match="greater than 0"):
        payload_schema.model_validate(
            {"create": {"run_id": str(value)}, "update": {"count": 0}}
        )


@pytest.mark.parametrize("schema", [ModelFields, DataclassFields])
def test_update_preserves_constraints_inside_nullable_fields(
    schema: type[ModelFields | DataclassFields],
) -> None:
    update = schema.Update
    value = UUID("019a78e8-8b7e-7000-8000-000000000001")
    assert update().model_dump(exclude_unset=True) == {}
    assert update(run_id=None, count=None).model_dump(exclude_unset=True) == {
        "run_id": None,
        "count": None,
    }
    assert update(run_id=str(value), optional_run_id=str(value), count=2).model_dump(
        exclude_unset=True
    ) == {"run_id": value, "optional_run_id": value, "count": 2}
    for field in ("run_id", "optional_run_id"):
        with pytest.raises(ValidationError, match="UUID version 7 expected"):
            update.model_validate({field: uuid4()})
    with pytest.raises(ValidationError, match="greater than 0"):
        update(count=0)
    properties = update.model_json_schema()["properties"]
    assert properties["run_id"]["anyOf"] == [
        {"format": "uuid7", "type": "string"},
        {"type": "null"},
    ]
    assert schema.__pydantic_fields__["run_id"].is_required()
    with pytest.raises(ValidationError, match="UUID version 7 expected"):
        schema.Create(run_id=uuid4())
