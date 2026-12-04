from functools import lru_cache
from typing import TYPE_CHECKING, Any, TypeVar, overload

from pydantic import TypeAdapter

T = TypeVar("T")

if TYPE_CHECKING:

    @overload
    def get_cached_adapter(type: type[T]) -> TypeAdapter[T]: ...

    @overload
    def get_cached_adapter(type: Any) -> TypeAdapter[Any]: ...

    def get_cached_adapter(type: Any) -> TypeAdapter[Any]: ...
else:

    @lru_cache(maxsize=100)
    def get_cached_adapter(type: Any) -> TypeAdapter[Any]:
        """Cached TypeAdapter factory to avoid recreating adapters for the same type."""
        return TypeAdapter(type)
