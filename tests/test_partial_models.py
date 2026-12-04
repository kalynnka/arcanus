from __future__ import annotations

from typing import Annotated
from uuid import UUID, uuid4

import pytest
from pydantic import UUID7, BaseModel, ConfigDict, Field, ValidationError

from arcanus import BaseTransmuter, Identity, Transmuter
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


@pytest.mark.parametrize("schema", [ModelFields, DataclassFields])
def test_update_preserves_constraints_inside_nullable_fields(
    schema: type[ModelFields | DataclassFields],
) -> None:
    update = schema.Update
    value = UUID("019a78e8-8b7e-7000-8000-000000000001")
    assert update().model_dump(exclude_unset=True) == {}
    assert update(run_id=None, count=None).model_dump(exclude_unset=True) == {  # type: ignore[ty:pydantic-discarded-extra-argument]
        "run_id": None,
        "count": None,
    }
    assert update(run_id=str(value), optional_run_id=str(value), count=2).model_dump(  # type: ignore[ty:pydantic-discarded-extra-argument]
        exclude_unset=True
    ) == {"run_id": value, "optional_run_id": value, "count": 2}
    for field in ("run_id", "optional_run_id"):
        with pytest.raises(ValidationError, match="UUID version 7 expected"):
            update.model_validate({field: uuid4()})
    with pytest.raises(ValidationError, match="greater than 0"):
        update(count=0)  # type: ignore[ty:pydantic-discarded-extra-argument]
    properties = update.model_json_schema()["properties"]
    assert properties["run_id"]["anyOf"] == [
        {"format": "uuid7", "type": "string"},
        {"type": "null"},
    ]
    assert schema.__pydantic_fields__["run_id"].is_required()
    with pytest.raises(ValidationError, match="UUID version 7 expected"):
        schema.Create(run_id=uuid4())  # type: ignore[ty:pydantic-discarded-extra-argument]


class NamedBase(BaseTransmuter):
    model_config = ConfigDict(from_attributes=True, validate_assignment=True)
    name: str


class ProjectMetadata(NamedBase):
    description: str | None = None


class Project(ProjectMetadata):
    enabled: bool = True


class UnrelatedSchema(BaseTransmuter):
    model_config = ConfigDict(from_attributes=True)
    name: str
    description: str | None = None


@dataclass(config=ConfigDict(from_attributes=True, validate_assignment=True))
class DataclassProject(Transmuter):
    name: str
    description: str | None = None
    enabled: bool = True


class PlainMetadata(BaseTransmuter):
    model_config = ConfigDict(validate_assignment=True)
    name: str
    description: str | None = None


class PlainProject(PlainMetadata):
    enabled: bool = True


@pytest.mark.parametrize(
    ("target_cls", "update_source"),
    [
        (Project, Project),
        (Project, ProjectMetadata),
        (DataclassProject, DataclassProject),
        (PlainProject, PlainProject),
        (PlainProject, PlainMetadata),
    ],
)
def test_absorb_preserves_partial_update_semantics(
    target_cls: type[Project | DataclassProject | PlainProject],
    update_source: type[
        Project | ProjectMetadata | DataclassProject | PlainProject | PlainMetadata
    ],
) -> None:
    update_cls = update_source.Update

    project = target_cls(name="original", description="keep")
    returned = project.absorb(update_cls(name="renamed"))  # type: ignore[ty:pydantic-discarded-extra-argument]
    assert returned is project
    assert project.name == "renamed"
    assert project.description == "keep"
    assert project.enabled is True

    project = target_cls(name="original", description="keep")
    project.absorb(update_cls(description="updated"))  # type: ignore[ty:pydantic-discarded-extra-argument]
    assert project.name == "original"
    assert project.description == "updated"
    assert project.enabled is True

    project = target_cls(name="original", description="keep")
    project.absorb(update_cls(description=None))  # type: ignore[ty:pydantic-discarded-extra-argument]
    assert project.name == "original"
    assert project.description is None
    assert project.enabled is True

    project = target_cls(name="original", description="keep")
    project.absorb(update_cls())
    assert project.name == "original"
    assert project.description == "keep"
    assert project.enabled is True

    project = target_cls(name="original", description="keep")
    with pytest.raises(ValidationError):
        project.absorb(update_cls(name=None))  # type: ignore[ty:pydantic-discarded-extra-argument]
    assert project.name == "original"
    assert project.description == "keep"


def test_absorb_accepts_ancestor_update_model() -> None:
    project = Project(name="original", description="keep")
    project.absorb(NamedBase.Update(name="renamed"))  # type: ignore[ty:pydantic-discarded-extra-argument]
    assert project.name == "renamed"
    assert project.description == "keep"
    assert project.enabled is True

    project.absorb(NamedBase.Update())
    assert project.name == "renamed"
    assert project.description == "keep"


def test_absorb_parent_update_uses_target_validation_and_immutable_fields() -> None:
    class LooseBase(BaseTransmuter):
        model_config = ConfigDict(from_attributes=True)
        id: int
        code: str
        name: str
        count: int

    class ProtectedTarget(LooseBase):
        model_config = ConfigDict(from_attributes=True, validate_assignment=True)
        id: Annotated[int, Identity] = Field(frozen=True)
        code: str = Field(frozen=True)
        count: Annotated[int, Field(gt=0)] = 1

    target = ProtectedTarget(id=1, code="immutable", name="original", count=5)
    target.absorb(LooseBase.Update(id=999, code="changed", name="renamed"))  # type: ignore[ty:pydantic-discarded-extra-argument]
    assert target.id == 1
    assert target.code == "immutable"
    assert target.name == "renamed"
    assert target.count == 5

    with pytest.raises(ValidationError, match="greater than 0"):
        target.absorb(LooseBase.Update(count=0))  # type: ignore[ty:pydantic-discarded-extra-argument]
    assert target.count == 5

    class ForbidExtraTarget(LooseBase):
        model_config = ConfigDict(
            from_attributes=True, validate_assignment=True, extra="forbid"
        )
        code: str = Field(frozen=True)
        description: str | None = None

    forbid_target = ForbidExtraTarget(
        id=1, code="immutable", name="original", count=5, description="keep"
    )
    forbid_target.absorb(LooseBase.Update(name="renamed"))  # type: ignore[ty:pydantic-discarded-extra-argument]
    assert forbid_target.code == "immutable"
    assert forbid_target.name == "renamed"
    assert forbid_target.description == "keep"

    with pytest.raises(ValidationError, match="extra_forbidden"):
        forbid_target.absorb(LooseBase.Update(code="changed"))  # type: ignore[ty:pydantic-discarded-extra-argument]
    assert forbid_target.code == "immutable"

    class AllowExtraTarget(LooseBase):
        model_config = ConfigDict(
            from_attributes=True, validate_assignment=True, extra="allow"
        )
        code: str = Field(frozen=True)

    allow_target = AllowExtraTarget(id=1, code="immutable", name="original", count=5)
    with pytest.raises(ValidationError, match="frozen_field"):
        allow_target.absorb(LooseBase.Update(code="changed"))  # type: ignore[ty:pydantic-discarded-extra-argument]
    assert allow_target.code == "immutable"


def test_absorb_parent_update_preserves_aliased_fields() -> None:
    class AliasedMetadata(BaseTransmuter):
        model_config = ConfigDict(from_attributes=True, validate_assignment=True)
        name: str = Field(alias="displayName")
        description: str | None = Field(default=None, alias="desc")

    class AliasedProject(AliasedMetadata):
        enabled: bool = True

    project = AliasedProject.model_validate({"displayName": "original", "desc": "keep"})
    project.absorb(AliasedMetadata.Update.model_validate({"displayName": "renamed"}))
    assert project.name == "renamed"
    assert project.description == "keep"
    assert project.enabled is True


def test_absorb_rejects_non_parent_and_non_update_models() -> None:
    class PlainPatch(BaseModel):
        name: str | None = None
        description: str | None = None

    class SubclassedUpdate(ProjectMetadata.Update):  # type: ignore[ty:unsupported-base]
        pass

    project = Project(name="original", description="keep")
    metadata = ProjectMetadata(name="original", description="keep")

    for invalid in (
        UnrelatedSchema.Update(name="renamed"),  # type: ignore[ty:pydantic-discarded-extra-argument]
        ProjectMetadata.Create(name="renamed"),  # type: ignore[ty:pydantic-discarded-extra-argument]
        PlainPatch(name="renamed"),
        SubclassedUpdate.model_validate({"name": "renamed"}),
    ):
        with pytest.raises(TypeError, match="Project.absorb\\(\\) expects"):
            project.absorb(invalid)

    with pytest.raises(TypeError, match="ProjectMetadata.absorb\\(\\) expects"):
        metadata.absorb(Project.Update(name="renamed"))  # type: ignore[ty:pydantic-discarded-extra-argument]

    assert project.name == "original"
    assert project.description == "keep"
    assert metadata.name == "original"
    assert metadata.description == "keep"
