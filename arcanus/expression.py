from __future__ import annotations

import operator as operators
from collections.abc import Iterable
from dataclasses import dataclass
from functools import reduce
from typing import (
    Any,
    Generic,
    Literal,
    Protocol,
    Self,
    TypeVar,
    cast,
    overload,
)

from pydantic.fields import FieldInfo
from typing_extensions import TypedDict

T = TypeVar("T")
NativeExpressionT = TypeVar("NativeExpressionT")
NativeOrderT_co = TypeVar("NativeOrderT_co", covariant=True)

ESCAPE_OPERATORS: frozenset[str] = frozenset(
    {
        "like",
        "ilike",
        "not_like",
        "not_ilike",
        "contains",
        "icontains",
        "not_contains",
        "starts_with",
        "startswith",
        "istartswith",
        "ends_with",
        "endswith",
        "iendswith",
    }
)
AUTOESCAPE_OPERATORS: frozenset[str] = frozenset(
    {
        "contains",
        "icontains",
        "not_contains",
        "starts_with",
        "startswith",
        "istartswith",
        "ends_with",
        "endswith",
        "iendswith",
    }
)


class PatternOptions(TypedDict, total=False):
    escape: str
    autoescape: bool


def pattern_options(
    operator: str,
    *,
    escape: str | None = None,
    autoescape: bool = False,
) -> PatternOptions:
    options: PatternOptions = {}
    if escape is not None:
        if operator not in ESCAPE_OPERATORS:
            raise ValueError(f"Operator {operator!r} does not support 'escape'")
        options["escape"] = escape
    if autoescape:
        if operator not in AUTOESCAPE_OPERATORS:
            raise ValueError(f"Operator {operator!r} does not support 'autoescape'")
        options["autoescape"] = True
    return options


class ExpressionCompiler(Protocol[NativeExpressionT, NativeOrderT_co]):
    def apply(
        self,
        column: Column[Any],
        operator: str,
        value: object,
        *,
        escape: str | None = None,
        autoescape: bool = False,
    ) -> NativeExpressionT: ...

    def and_(self, expressions: tuple[NativeExpressionT, ...]) -> NativeExpressionT: ...

    def or_(self, expressions: tuple[NativeExpressionT, ...]) -> NativeExpressionT: ...

    def not_(self, expression: NativeExpressionT) -> NativeExpressionT: ...

    def any_(
        self, column: Column[Any], value: Expression[bool] | None
    ) -> NativeExpressionT: ...

    def has(
        self, column: Column[Any], value: Expression[bool] | None
    ) -> NativeExpressionT: ...

    def order(self, order: Order[Any]) -> NativeOrderT_co: ...


class NativeExpressionCompiler(ExpressionCompiler[Any, Any]):
    def apply(
        self,
        column: Column[Any],
        operator: str,
        value: object,
        *,
        escape: str | None = None,
        autoescape: bool = False,
    ) -> Any:
        options = pattern_options(operator, escape=escape, autoescape=autoescape)
        native = column.native
        if operator == "is_":
            return native.is_(unwrap(value))
        if operator == "is_not":
            return native.is_not(unwrap(value))
        if operator == "is_null":
            return native.is_(None) if unwrap(value) else native.is_not(None)
        if operator == "between":
            left, right = cast(tuple[object, object], unwrap(value))
            return native.between(left, right)

        operation = (
            None if operator == "contains" else getattr(operators, operator, None)
        )
        if operation is not None:
            return operation(native, unwrap(value))

        if operator == "not_contains":
            return operators.invert(native.contains(unwrap(value), **options))

        method_name = operator.replace("_with", "with")
        native_method = getattr(native, method_name, None)
        if native_method is None:
            raise ValueError(f"Unsupported expression operator: {operator}")
        return native_method(unwrap(value), **options)

    def and_(self, expressions: tuple[Any, ...]) -> Any:
        return reduce(operators.and_, expressions)

    def or_(self, expressions: tuple[Any, ...]) -> Any:
        return reduce(operators.or_, expressions)

    def not_(self, expression: Any) -> Any:
        return operators.invert(expression)

    def any_(self, column: Column[Any], value: Expression[bool] | None) -> Any:
        native = column.native
        expression = unwrap(value)
        any_method = getattr(native, "any", None)
        if any_method is None:
            raise ValueError("Any expression requires a collection relationship column")
        return any_method(expression) if expression is not None else any_method()

    def has(self, column: Column[Any], value: Expression[bool] | None) -> Any:
        native = column.native
        expression = unwrap(value)
        has_method = getattr(native, "has", None)
        if has_method is None:
            raise ValueError("Has expression requires a scalar relationship column")
        return has_method(expression) if expression is not None else has_method()

    def order(self, order: Order[Any]) -> Any:
        native = order.column.native
        return native.desc() if order.descending else native.asc()


def and_(expressions: Iterable[Expression[bool]]) -> Expression[bool]:
    return Expression(kind="and", expressions=tuple(expressions))


def or_(expressions: Iterable[Expression[bool]]) -> Expression[bool]:
    return Expression(kind="or", expressions=tuple(expressions))


def not_(expression: Expression[bool]) -> Expression[bool]:
    return Expression(kind="not", expressions=(expression,))


def any_(
    column: Column[Any], value: Expression[bool] | None = None
) -> Expression[bool]:
    return Expression(kind="any", column=column, value=value)


def has(column: Column[Any], value: Expression[bool] | None = None) -> Expression[bool]:
    return Expression(kind="has", column=column, value=value)


# TODO: Add a true expression-level exists(subquery) once Arcanus has a typed
# subquery abstraction; relationship criteria should stay on any_/has.
def unwrap(value: object) -> object:
    if isinstance(value, (Column, Expression, Order)):
        return value()
    if isinstance(value, tuple):
        return tuple(unwrap(item) for item in value)
    if isinstance(value, list):
        return [unwrap(item) for item in value]
    return value


def dump(value: object) -> object:
    if isinstance(value, (Column, Expression, Order)):
        return value.dump()
    if isinstance(value, tuple):
        return [dump(item) for item in value]
    if isinstance(value, list):
        return [dump(item) for item in value]
    return value


@dataclass(frozen=True, eq=False)
class Column(Generic[T]):
    owner: type[Any]
    field_name: str
    used_name: str
    info: FieldInfo
    annotation: object
    native: Any

    @property
    def is_association(self) -> bool:
        return self.field_name in getattr(self.owner, "model_associations", {})

    def __getattr__(self, name: str) -> Any:
        if name == "__clause_element__":
            raise AttributeError(name)
        return getattr(self.native, name)

    def __str__(self) -> str:
        return str(self.native)

    def __hash__(self) -> int:
        return hash(self.native)

    def __call__(self, compiler: object | None = None) -> Any:
        return self.native

    def __clause_element__(self) -> Any:
        # SQLAlchemy inspects this hook structurally when columns enter SQL clauses.
        return self.native

    def dump(self) -> str:
        return self.used_name

    def operate(
        self,
        operator: str,
        value: object,
        *,
        escape: str | None = None,
        autoescape: bool = False,
    ) -> Expression[bool]:
        return Expression(
            kind="comparison",
            column=self,
            operator=operator,
            value=value,
            escape=escape,
            autoescape=autoescape,
        )

    def any(self, value: Expression[bool] | None = None) -> Expression[bool]:
        return any_(self, value)

    def has(self, value: Expression[bool] | None = None) -> Expression[bool]:
        return has(self, value)

    def __lt__(self, value: object) -> Expression[bool]:
        return self.operate("lt", value)

    def __le__(self, value: object) -> Expression[bool]:
        return self.operate("le", value)

    def __eq__(self, value: object) -> Expression[bool]:  # type: ignore[override, ty:incompatible-method-override]
        return self.operate("eq", value)

    def __ne__(self, value: object) -> Expression[bool]:  # type: ignore[override, ty:incompatible-method-override]
        return self.operate("ne", value)

    def __gt__(self, value: object) -> Expression[bool]:
        return self.operate("gt", value)

    def __ge__(self, value: object) -> Expression[bool]:
        return self.operate("ge", value)

    def like(self, value: str, escape: str | None = None) -> Expression[bool]:
        return self.operate("like", value, escape=escape)

    def ilike(self, value: str, escape: str | None = None) -> Expression[bool]:
        return self.operate("ilike", value, escape=escape)

    def not_like(self, value: str, escape: str | None = None) -> Expression[bool]:
        return self.operate("not_like", value, escape=escape)

    def in_(self, value: object) -> Expression[bool]:
        return self.operate("in_", value)

    def not_in(self, value: object) -> Expression[bool]:
        return self.operate("not_in", value)

    def is_(self, value: object) -> Expression[bool]:
        return self.operate("is_", value)

    def is_not(self, value: object) -> Expression[bool]:
        return self.operate("is_not", value)

    def contains(
        self,
        value: object,
        escape: str | None = None,
        autoescape: bool = False,
    ) -> Expression[bool]:
        return self.operate("contains", value, escape=escape, autoescape=autoescape)

    def icontains(
        self,
        value: object,
        escape: str | None = None,
        autoescape: bool = False,
    ) -> Expression[bool]:
        return self.operate("icontains", value, escape=escape, autoescape=autoescape)

    def not_contains(
        self,
        value: object,
        escape: str | None = None,
        autoescape: bool = False,
    ) -> Expression[bool]:
        return self.operate("not_contains", value, escape=escape, autoescape=autoescape)

    def starts_with(
        self,
        value: str,
        escape: str | None = None,
        autoescape: bool = False,
    ) -> Expression[bool]:
        return self.operate("starts_with", value, escape=escape, autoescape=autoescape)

    def istartswith(
        self,
        value: str,
        escape: str | None = None,
        autoescape: bool = False,
    ) -> Expression[bool]:
        return self.operate("istartswith", value, escape=escape, autoescape=autoescape)

    def ends_with(
        self,
        value: str,
        escape: str | None = None,
        autoescape: bool = False,
    ) -> Expression[bool]:
        return self.operate("ends_with", value, escape=escape, autoescape=autoescape)

    def iendswith(
        self,
        value: str,
        escape: str | None = None,
        autoescape: bool = False,
    ) -> Expression[bool]:
        return self.operate("iendswith", value, escape=escape, autoescape=autoescape)

    def not_ilike(self, value: str, escape: str | None = None) -> Expression[bool]:
        return self.operate("not_ilike", value, escape=escape)

    def between(self, left: object, right: object) -> Expression[bool]:
        return self.operate("between", (left, right))

    def match(self, value: object) -> Expression[bool]:
        return self.operate("match", value)

    def regexp_match(self, value: object) -> Expression[bool]:
        return self.operate("regexp_match", value)

    def startswith(
        self,
        value: str,
        escape: str | None = None,
        autoescape: bool = False,
    ) -> Expression[bool]:
        return self.starts_with(value, escape=escape, autoescape=autoescape)

    def endswith(
        self,
        value: str,
        escape: str | None = None,
        autoescape: bool = False,
    ) -> Expression[bool]:
        return self.ends_with(value, escape=escape, autoescape=autoescape)

    def asc(self) -> Order[T]:
        return Order(column=self, descending=False)

    def desc(self) -> Order[T]:
        return Order(column=self, descending=True)


@dataclass(frozen=True, eq=False)
class Expression(Generic[T]):
    kind: Literal["comparison", "any", "has", "and", "or", "not"]
    column: Column[Any] | None = None
    operator: str | None = None
    value: object | None = None
    expressions: tuple[Expression[bool], ...] = ()
    escape: str | None = None
    autoescape: bool = False

    def __post_init__(self) -> None:
        if self.escape is not None or self.autoescape:
            if self.kind != "comparison" or self.operator is None:
                raise ValueError(
                    "Pattern options require a comparison expression with an operator"
                )
            pattern_options(
                self.operator, escape=self.escape, autoescape=self.autoescape
            )

    def __and__(self, other: Expression[bool]) -> Expression[bool]:
        return and_((cast(Expression[bool], self), other))

    def __or__(self, other: Expression[bool]) -> Expression[bool]:
        return or_((cast(Expression[bool], self), other))

    def __invert__(self) -> Expression[bool]:
        return not_(cast(Expression[bool], self))

    def __clause_element__(self) -> Any:
        # SQLAlchemy inspects this hook structurally when expressions enter SQL clauses.
        return self()

    @overload
    def __call__(self) -> Any: ...

    @overload
    def __call__(
        self, compiler: ExpressionCompiler[NativeExpressionT, NativeOrderT_co]
    ) -> NativeExpressionT: ...

    def __call__(
        self,
        compiler: ExpressionCompiler[NativeExpressionT, NativeOrderT_co] | None = None,
    ) -> NativeExpressionT | Any:
        if compiler is None:
            # Local import avoids a startup cycle while materia creates its compiler.
            from arcanus.materia.base import active_materia

            compiler = active_materia.get().expression_compiler
        if self.kind == "comparison":
            if self.column is None or self.operator is None:
                raise ValueError("Comparison expression requires a column and operator")
            return compiler.apply(
                self.column,
                self.operator,
                self.value,
                escape=self.escape,
                autoescape=self.autoescape,
            )
        if self.kind == "any":
            if self.column is None:
                raise ValueError("Any expression requires a column")
            return compiler.any_(self.column, cast(Expression[bool] | None, self.value))
        if self.kind == "has":
            if self.column is None:
                raise ValueError("Has expression requires a column")
            return compiler.has(self.column, cast(Expression[bool] | None, self.value))

        if self.kind == "and":
            return compiler.and_(
                tuple(expression(compiler) for expression in self.expressions)
            )
        if self.kind == "or":
            return compiler.or_(
                tuple(expression(compiler) for expression in self.expressions)
            )
        if self.kind == "not":
            if len(self.expressions) != 1:
                raise ValueError("Not expression requires exactly one expression")
            return compiler.not_(self.expressions[0](compiler))
        raise ValueError(f"Unsupported expression kind: {self.kind}")

    def dump(self) -> dict[str, object]:
        if self.kind == "comparison":
            if self.column is None or self.operator is None:
                raise ValueError("Comparison expression requires a column and operator")
            key = "in" if self.operator == "in_" else self.operator
            dumped_value = dump(self.value)
            options = pattern_options(
                self.operator, escape=self.escape, autoescape=self.autoescape
            )
            if options:
                return {
                    self.column.used_name: {key: {"value": dumped_value, **options}}
                }
            return {self.column.used_name: {key: dumped_value}}
        if self.kind in {"any", "has"}:
            if self.column is None:
                raise ValueError(f"{self.kind.title()} expression requires a column")
            return {self.column.used_name: dump(self.value)}
        if self.kind in {"and", "or"}:
            return {self.kind: [expression.dump() for expression in self.expressions]}
        if self.kind == "not":
            if len(self.expressions) != 1:
                raise ValueError("Not expression requires exactly one expression")
            return {"not": self.expressions[0].dump()}
        raise ValueError(f"Unsupported expression kind: {self.kind}")


@dataclass(frozen=True, eq=False)
class Order(Generic[T]):
    column: Column[T]
    descending: bool = False

    def __clause_element__(self) -> Any:
        # SQLAlchemy inspects this hook structurally when orders enter SQL clauses.
        return self()

    @overload
    def __call__(self) -> Any: ...

    @overload
    def __call__(
        self, compiler: ExpressionCompiler[NativeExpressionT, NativeOrderT_co]
    ) -> NativeOrderT_co: ...

    def __call__(
        self,
        compiler: ExpressionCompiler[NativeExpressionT, NativeOrderT_co] | None = None,
    ) -> NativeOrderT_co | Any:
        if compiler is None:
            # Local import avoids a startup cycle while materia creates its compiler.
            from arcanus.materia.base import active_materia

            compiler = active_materia.get().expression_compiler
        return compiler.order(self)

    def dump(self) -> str:
        column = self.column
        return f"-{column.used_name}" if self.descending else f"+{column.used_name}"

    def reverse(self) -> Self:
        return type(self)(column=self.column, descending=not self.descending)
