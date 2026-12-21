from __future__ import annotations

from collections.abc import Iterable
from copy import copy
from dataclasses import dataclass
from typing import TYPE_CHECKING, Generic, TypeVar, assert_type

import pytest
from pydantic import BaseModel, TypeAdapter, ValidationError
from pydantic.dataclasses import dataclass as pydantic_dataclass
from sqlalchemy import IteratorResult, Result, inspect, select, update
from sqlalchemy.engine.result import SimpleResultMetaData
from sqlalchemy.ext.asyncio import AsyncResult
from sqlalchemy.orm import Session as NativeSession

from arcanus.association import (
    DefferedAssociation,
    GroupedRelationship,
    MappedRelationship,
    Relation,
    RelationCollection,
    RelationGroupMap,
    RelationMap,
    RelationSet,
    Relationships,
    TypedRelationMap,
)
from arcanus.base import (
    BaseTransmuter,
    TransmuterProxied,
    TransmuterProxiedMixin,
    validated,
    validation_context,
)
from arcanus.criteria import Ordering
from arcanus.dataclass import make_transmuter_dataclass
from arcanus.materia.base import BidirectonDict
from arcanus.materia.redis import AsyncRedis, Redis, RedisMateria
from arcanus.materia.sqlalchemy import (
    AsyncSession,
    Session,
    SqlalchemyMateria,
    defaultload,
)
from arcanus.materia.sqlalchemy.collections import KeyFuncListDict
from arcanus.materia.sqlalchemy.options import LoadOption
from arcanus.materia.sqlalchemy.result import AdaptedResult, AsyncAdaptedResult
from tests import models, transmuters

K = TypeVar("K")
V = TypeVar("V")


class KeysOnly(Generic[K, V]):
    data: dict[K, V]

    def __init__(self, data: dict[K, V]) -> None:
        self.data = data

    def keys(self) -> list[K]:
        return list(self.data)

    def __getitem__(self, key: K) -> V:
        return self.data[key]


class Item(BaseTransmuter):
    name: str


class Collections(BaseTransmuter):
    sequence: RelationCollection[Item] = Relationships()
    items: RelationSet[Item] = Relationships(unique=True)
    mapping: RelationMap[str, Item] = MappedRelationship()
    groups: RelationGroupMap[str, Item] = GroupedRelationship()


def test_sqlalchemy_collection_decorators_preserve_types_and_roles() -> None:
    grouped = KeyFuncListDict[str, Item](lambda item: item.name)
    item = Item(name="item")
    grouped.set(item)
    assert assert_type(grouped["item"], list[Item]) == [item]
    assert list(grouped._values()) == [item]
    grouped.remove(item)
    assert grouped == {}
    assert getattr(KeyFuncListDict.set, "_sa_instrument_role", None) == "appender"
    assert getattr(KeyFuncListDict.remove, "_sa_instrument_role", None) == "remover"
    assert getattr(KeyFuncListDict._values, "_sa_instrument_role", None) == "iterator"


def test_transmuter_accepts_pydantic_generic_keyword() -> None:
    assert Item.__class_getitem__(typevar_values="name").field_name == "name"


def test_transmuter_specializes_multiple_types_and_forward_references() -> None:
    class Pair(BaseTransmuter, Generic[K, V]):
        key: K
        value: V

    specialized = Pair[int, str]
    assert Pair.__class_getitem__(typevar_values=(int, str)) is specialized
    assert specialized.model_validate({"key": "1", "value": "value"}).key == 1
    assert Pair["int", "str"].model_validate(
        {"key": "2", "value": "value"}
    ).model_dump() == {"key": 2, "value": "value"}


def test_update_preserves_forward_references_and_none_fields() -> None:
    class Pending(BaseTransmuter):
        value: DeferredValue
        empty: None = None

    update = Pending.Update

    class DeferredValue(BaseModel):
        number: int

    update.model_rebuild(_types_namespace={"DeferredValue": DeferredValue})
    assert update.model_validate({"value": {"number": "1"}}).model_dump() == {
        "value": {"number": 1},
        "empty": None,
    }
    assert update.model_validate({"value": None}).model_dump() == {
        "value": None,
        "empty": None,
    }


def test_association_peek_preserves_loaded_type() -> None:
    relation = TypeAdapter(Relation[Item]).validate_python({"name": "standalone"})
    assert assert_type(relation.peek(), Item | None) is relation.value
    optional = TypeAdapter(Relation[Item | None]).validate_python(None)
    assert assert_type(optional.peek(), Item | None) is None

    collections = Collections()
    assert (
        assert_type(collections.sequence.peek(), RelationCollection[Item] | None)
        is collections.sequence
    )
    assert (
        assert_type(collections.items.peek(), RelationSet[Item] | None)
        is collections.items
    )
    assert (
        assert_type(collections.mapping.peek(), RelationMap[str, Item] | None)
        is collections.mapping
    )
    assert (
        assert_type(collections.groups.peek(), RelationGroupMap[str, Item] | None)
        is collections.groups
    )


async def test_relation_await_preserves_result_type() -> None:
    item = Item(name="item")
    relation = TypeAdapter(Relation[Item]).validate_python(item)
    assert assert_type(await relation, Item) is item


@pytest.mark.parametrize("item", [Item(name="item"), None])
async def test_nullable_relation_await_preserves_result_type(item: Item | None) -> None:
    relation = TypeAdapter(Relation[Item | None]).validate_python(item)
    assert assert_type(await relation, Item | None) is item


@pytest.mark.parametrize(
    "media",
    [transmuters.ImageMedia(name="image"), transmuters.VideoMedia(name="video")],
)
async def test_polymorphic_relation_await_preserves_result_type(
    media: transmuters.ImageMedia | transmuters.VideoMedia,
) -> None:
    relation = TypeAdapter(
        Relation[transmuters.ImageMedia | transmuters.VideoMedia]
    ).validate_python(media)
    assert (
        assert_type(await relation, transmuters.ImageMedia | transmuters.VideoMedia)
        is media
    )
    optional = TypeAdapter(
        Relation[transmuters.ImageMedia | transmuters.VideoMedia | None]
    ).validate_python(None)
    assert (
        assert_type(
            await optional, transmuters.ImageMedia | transmuters.VideoMedia | None
        )
        is None
    )


async def test_collection_await_preserves_result_types() -> None:
    collections = Collections()
    assert (
        assert_type(await collections.sequence, RelationCollection[Item])
        is collections.sequence
    )
    assert assert_type(await collections.items, RelationSet[Item]) is collections.items
    assert (
        assert_type(await collections.mapping, RelationMap[str, Item])
        is collections.mapping
    )
    assert (
        assert_type(await collections.groups, RelationGroupMap[str, Item])
        is collections.groups
    )
    gallery = transmuters.Gallery(name="gallery")
    assert (
        assert_type(await gallery.media, TypedRelationMap[transmuters.DocumentMedia])
        is gallery.media
    )


async def test_collection_iteration_preserves_item_and_key_types() -> None:
    class Numbered(BaseTransmuter):
        mapping: RelationMap[int, Item] = MappedRelationship()
        groups: RelationGroupMap[int, Item] = GroupedRelationship()

    item = Item(name="item")
    collections = Collections()
    collections.sequence.append(item)
    collections.items.add(item)
    numbered = Numbered()
    numbered.mapping[1] = item
    numbered.groups[2] = [item]
    gallery = transmuters.Gallery(name="gallery")
    gallery.media["image"] = transmuters.ImageMedia(name="image")

    assert assert_type(next(iter(await collections.sequence)), Item) is item
    assert assert_type(next(iter(await collections.items)), Item) is item
    assert assert_type(next(iter(await numbered.mapping)), int) == 1
    assert assert_type(next(iter(await numbered.groups)), int) == 2
    assert assert_type(next(iter(await gallery.media)), str) == "image"


def test_collection_bless_preserves_validated_iterables() -> None:
    collections = Collections()
    item = Item(name="existing")
    items = [item]
    pair = (item, item)
    assert assert_type(collections.sequence.bless(item), Item) is item
    assert assert_type(collections.sequence.bless(items), list[Item]) is items
    assert assert_type(collections.sequence.bless(pair), Iterable[Item]) is pair
    assert collections.mapping.bless_value(item) is item
    assert collections.groups.bless_value(item) is item


def test_association_bless_validates_dictionary_payloads() -> None:
    collections = Collections()
    items = collections.items.bless([{"name": "item"}])
    assert {item.name for item in items} == {"item"}
    assert collections.mapping.bless_value({"name": "mapped"}).name == "mapped"
    assert collections.groups.bless_value({"name": "grouped"}).name == "grouped"
    with pytest.raises(ValidationError):
        collections.items.bless([{"name": 1}])
    with pytest.raises(ValidationError):
        collections.mapping.bless_value({"name": 1})
    with pytest.raises(ValidationError):
        collections.groups.bless_value({"name": 1})


def test_construct_prepares_explicit_associations_when_narrowing() -> None:
    class Child(Collections):
        label: str = "child"

    with SqlalchemyMateria():
        item = Item(name="item")
        sequence = RelationCollection([item])
        parent = Collections.model_construct(sequence=sequence)
        assert sequence.__instance__ is parent
        assert sequence.field_name == "sequence"
        assert list(sequence) == [item]

        child_sequence = RelationCollection([item])
        child = Child.model_construct(data=parent, sequence=child_sequence)
        assert child_sequence.__instance__ is child
        assert child_sequence.field_name == "sequence"
        assert list(child_sequence) == [item]
        assert child.label == "child"
        assert sequence.__instance__ is parent


def test_group_map_update_validates_keyword_keys() -> None:
    class Numbered(BaseTransmuter):
        groups: RelationGroupMap[int, Item] = GroupedRelationship()

    numbered = Numbered()
    item = Item(name="item")
    numbered.groups.update(KeysOnly({1: [item]}), **{"2": [item]})
    assert numbered.groups == {1: [item], 2: [item]}
    assert numbered.groups.bless_key("2") == 2
    with pytest.raises(ValidationError):
        numbered.groups.bless_key("invalid")


def test_deferred_association_copy_preserves_sentinel() -> None:
    sentinel = DefferedAssociation()
    assert copy(sentinel) is sentinel


def test_registry_lookup_preserves_key_and_value_types() -> None:
    registry = BidirectonDict[str, int]({"first": 1})
    assert assert_type(registry.get("first"), int | None) == 1
    assert assert_type(registry.reverse.get(1), str | None) == "first"
    registry["second"] = 2
    assert registry.reverse[2] == "second"
    assert registry.reverse.reverse is registry


def test_dataclass_factory_preserves_class_type() -> None:
    @pydantic_dataclass
    class Record:
        count: int

    generated = make_transmuter_dataclass(Record)
    assert_type(generated, type[Record])
    instance = generated(count=3)
    assert_type(instance, Record)
    assert instance.count == 3
    assert issubclass(generated, Record)
    assert make_transmuter_dataclass(generated) is generated
    with pytest.raises(TypeError, match="not a pydantic dataclass"):
        make_transmuter_dataclass(Item)


def test_collection_extend_validates_dictionary_inputs() -> None:
    collections = Collections()
    payloads: list[dict[str, str]] = [{"name": "from dict"}]
    item = Item(name="existing")
    collections.sequence.extend(payloads)
    collections.sequence.extend([item, {"name": "mixed"}])
    assert [value.name for value in collections.sequence] == [
        "from dict",
        "existing",
        "mixed",
    ]
    assert_type(collections.sequence[0], Item)
    assert collections.sequence[1] is item
    with pytest.raises(ValidationError):
        collections.sequence.extend([{"name": 1}])
    assert len(collections.sequence) == 3


def test_heterogeneous_set_operations() -> None:
    collections = Collections()
    item = Item(name="item")
    collections.items.add(item)
    assert assert_type(collections.items.union([1]), set[Item | int]) == {item, 1}
    assert assert_type(collections.items | frozenset({1}), set[Item | int]) == {item, 1}
    assert assert_type(collections.items ^ {1: None}.keys(), set[Item | int]) == {
        item,
        1,
    }
    assert collections.items <= frozenset({item})
    collections.items.discard("absent")
    collections.items.difference_update([1])
    assert collections.items == {item}


@pytest.mark.parametrize("equal_foreign_value", [False, True])
def test_set_discard_synchronizes_provider(equal_foreign_value: bool) -> None:
    class NamedItem(Item):
        def __hash__(self) -> int:
            return hash(self.name)

        def __eq__(self, other) -> bool:
            return self.name == other if isinstance(other, str) else self is other

    @dataclass
    class SetProvider(TransmuterProxiedMixin):
        items: set[models.Author]

    item = NamedItem(name="item")
    other = NamedItem(name="other")
    item_provider = models.Author(name="item", field="Physics")
    other_provider = models.Author(name="other", field="Physics")
    assert isinstance(item_provider, TransmuterProxied)
    assert isinstance(other_provider, TransmuterProxied)
    item.__transmuter_provided__ = item_provider
    other.__transmuter_provided__ = other_provider
    collections = Collections()
    collections.items.update([item, other])
    provider = SetProvider({item_provider, other_provider})
    assert isinstance(provider, TransmuterProxied)
    collections.__transmuter_provided__ = provider

    target = item.name if equal_foreign_value else item
    collections.items.discard(target)
    assert collections.items == {other}
    assert provider.items == {other_provider}

    collections.items.discard(target)
    assert collections.items == {other}
    assert provider.items == {other_provider}


@pytest.mark.parametrize("default", [0, 1])
def test_mapping_protocol_and_default_types(default: int) -> None:
    collections = Collections()
    item = Item(name="item")
    values = KeysOnly({"item": item})
    collections.mapping.update(values)
    collections.mapping |= values
    assert_type(collections.mapping, RelationMap[str, Item])
    assert assert_type(collections.mapping.get("item", item), Item) is item
    assert (
        assert_type(collections.mapping.get("missing", default), Item | int) == default
    )
    assert assert_type(collections.mapping.get("missing"), Item | None) is None
    assert assert_type(
        collections.mapping | {1: "value"}, dict[str | int, Item | str]
    ) == {
        "item": item,
        1: "value",
    }
    collections.groups.update(KeysOnly({"item": [item]}))
    collections.groups |= KeysOnly({"other": [item]})
    assert_type(collections.groups, RelationGroupMap[str, Item])
    assert assert_type(collections.groups.get("item", []), list[Item]) == [item]
    assert (
        assert_type(collections.groups.get("missing", default), list[Item] | int)
        == default
    )
    assert assert_type(
        collections.groups | {1: "value"}, dict[str | int, list[Item] | str]
    ) == {"item": [item], "other": [item], 1: "value"}
    assert collections.groups.setdefault("empty", None) == []
    assert collections.mapping.setdefault("empty", None) is None


def test_redis_bless_keyword_compatibility() -> None:
    materia = RedisMateria()
    assert materia.bless(materia="base")(transmuter_cls=Item) is Item
    assert materia.key_prefixes[Item] == "base"
    materia.bless(key_prefix="redis")(Item)
    assert materia.key_prefixes[Item] == "redis"
    materia.bless("positional")(Item)
    assert materia.key_prefixes[Item] == "positional"
    with pytest.raises(TypeError, match="either materia or key_prefix"):
        materia.bless("base", key_prefix="redis")


def test_native_relationship_loading() -> None:
    provider = models.Author(name="Native", field="Physics")
    with Session() as session:
        session.enable_relationship_loading(provider)
        assert inspect(provider).session is session


def test_loader_options_accept_native_positional_arguments() -> None:
    with transmuters.sqlalchemy_materia:
        option = defaultload(transmuters.Book["author"])
        for attr in (transmuters.Author["books"], models.Author.books):
            assert isinstance(
                assert_type(option.joinedload(attr, True), LoadOption), LoadOption
            )
            assert isinstance(
                assert_type(option.raiseload(attr, True), LoadOption), LoadOption
            )
            assert isinstance(
                assert_type(
                    option.contains_eager(attr, models.Book.__table__, False, True),
                    LoadOption,
                ),
                LoadOption,
            )


def test_session_exit_accepts_native_keyword_arguments() -> None:
    context = validated.get()
    session = Session()
    session.__enter__()
    try:
        assert validated.get() is not context
    finally:
        session.__exit__(type_=None, value=None, traceback=None)
    assert validated.get() is context


def test_ordering_accepts_pydantic_generic_keyword() -> None:
    assert Ordering.__class_getitem__(typevar_values=Item) is Ordering[Item]


def test_transmuter_relationship_loading_registers_validation_context() -> None:
    with transmuters.sqlalchemy_materia:
        author = transmuters.Author(name="Transmuter", field="Physics")
        provider = author.__transmuter_provided__
        assert isinstance(provider, models.Author)
        with Session() as session:
            assert provider not in validated.get()
            session.enable_relationship_loading(author)
            assert inspect(provider).session is session
            assert validated.get()[provider] is author
            assert transmuters.Author.model_validate(provider) is author


def test_mapping_result_wraps_native_result() -> None:
    source = IteratorResult(SimpleResultMetaData(["value"]), iter([(1,), (2,)]))
    result = AdaptedResult(source, entities=(int,), force_revalidate=True)
    mapping = result.mappings()
    assert mapping.fetchall() == [
        {"value": 1},
        {"value": 2},
    ]
    mapping.close()
    assert source.closed and result.closed and mapping.closed


def test_frozen_result_preserves_tuple_adaptation_and_replay() -> None:
    source = IteratorResult(
        SimpleResultMetaData(["number", "name"]), iter([("1", "first")])
    )
    frozen = AdaptedResult(source, entities=(int, str)).freeze()
    assert frozen.adapter.validate_python(["2", "second"]) == (2, "second")
    assert frozen().all() == [(1, "first")]
    assert frozen().all() == [(1, "first")]


@pytest.mark.asyncio
@pytest.mark.parametrize("mappings", [False, True])
async def test_async_result_adapts_tuple_values(mappings: bool) -> None:
    source = IteratorResult(
        SimpleResultMetaData(["number", "item"]),
        iter([("1", {"name": "first"})]),
    )
    result = AsyncAdaptedResult(source, entities=(int, Item))
    if mappings:
        row = await result.mappings().one()
        assert row["number"] == 1
        assert isinstance(row["item"], Item)
        assert row["item"].name == "first"
    else:
        number, item = await result.one()
        assert number == 1
        assert isinstance(item, Item)
        assert item.name == "first"


@pytest.mark.parametrize("force_revalidate", [False, True])
def test_scalar_result_preserves_refresh_and_close(force_revalidate: bool) -> None:
    with transmuters.sqlalchemy_materia, validation_context():
        provider = models.Author(name="before", field="Physics")
        author = transmuters.Author.model_validate(provider, from_attributes=True)
        provider.name = "after"
        source = IteratorResult(SimpleResultMetaData(["author"]), iter([(provider,)]))
        result = AdaptedResult(
            source,
            entities=(transmuters.Author,),
            force_revalidate=force_revalidate,
        )
        scalars = result.scalars().yield_per(1)
        assert scalars.one() is author
        assert author.name == ("after" if force_revalidate else "before")
        scalars.close()
        assert source.closed and result.closed and scalars.closed


@pytest.mark.asyncio
async def test_async_result_close() -> None:
    source = IteratorResult(SimpleResultMetaData(["value"]), iter([(1,)]))
    result = AsyncAdaptedResult(source, entities=(int,))
    await result.close()
    assert source.closed and result.closed


def test_async_session_validates_sync_session_type() -> None:
    session = AsyncSession()
    assert isinstance(session.transmuter_session, Session)
    session.sync_session.close()
    session.sync_session = NativeSession()
    with pytest.raises(TypeError, match="Arcanus sync Session"):
        _ = session.transmuter_session
    session.sync_session.close()


if TYPE_CHECKING:
    from arcanus.expression import Column, Expression

    async def check_redis_result_types(client: Redis, async_client: AsyncRedis) -> None:
        assert_type(client.tget(Item, 1), Item | None)
        assert_type(client.tmget(Item, 1, 2), list[Item | None])
        assert_type(await async_client.tget(Item, 1), Item | None)
        assert_type(await async_client.tmget(Item, 1, 2), list[Item | None])

    async def check_statement_types(
        session: Session, async_session: AsyncSession, column: Column[str]
    ) -> None:
        statement = select(models.Author.id, models.Author.name)
        assert_type(session.execute(statement), Result[tuple[int, str]])
        assert_type(await async_session.stream(statement), AsyncResult[tuple[int, str]])
        assert_type(session.merge(models.Author()), models.Author)
        assert_type(
            session.execute(update(models.Author).returning(models.Author.id)),
            Result[tuple[int]],
        )
        assert_type(column.like("a/%", escape="/"), Expression[bool])
        assert_type(column.ilike("a/%", escape="/"), Expression[bool])
        assert_type(column.not_like("a/%", escape="/"), Expression[bool])
        assert_type(column.not_ilike("a/%", escape="/"), Expression[bool])
        assert_type(column.contains("a%b", autoescape=True), Expression[bool])
        assert_type(
            column.icontains("a%b", escape="^", autoescape=True), Expression[bool]
        )
        assert_type(column.not_contains("a_b", autoescape=True), Expression[bool])
        assert_type(column.starts_with("a_", autoescape=True), Expression[bool])
        assert_type(
            column.startswith("a_", escape="/", autoescape=True), Expression[bool]
        )
        assert_type(column.istartswith("a_", autoescape=True), Expression[bool])
        assert_type(column.ends_with("a%", autoescape=True), Expression[bool])
        assert_type(
            column.endswith("a%", escape="/", autoescape=True), Expression[bool]
        )
        assert_type(column.iendswith("a%", autoescape=True), Expression[bool])
