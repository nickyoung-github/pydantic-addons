"""HeldInArrow: which a class is of by having its methods"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Self

from pydantic_addons import HeldInArrow


@dataclass(frozen=True)
class Held:
    name: str

    @classmethod
    def __arrow_tables__(
        cls, objects: Sequence[Self]
    ) -> tuple[Any, Mapping[str, Any]]:
        return [{"name": obj.name} for obj in objects], {}

    @classmethod
    def __from_arrow_tables__(
        cls, root: Any, shared: Mapping[str, Any], given: Mapping[str, Sequence[Any]]
    ) -> Sequence[Self]:
        return tuple(cls(**row) for row in root)


@dataclass(frozen=True)
class Written:
    """Not read"""

    name: str

    @classmethod
    def __arrow_tables__(
        cls, objects: Sequence[Self]
    ) -> tuple[Any, Mapping[str, Any]]:
        return [], {}


def held(cls: type[HeldInArrow], objects: Sequence[Any]) -> Sequence[Any]:
    root, shared = cls.__arrow_tables__(objects)
    return cls.__from_arrow_tables__(root, shared, {})


def test_a_class_is_of_it_by_its_methods():
    assert issubclass(Held, HeldInArrow)
    assert not issubclass(Written, HeldInArrow) and not issubclass(str, HeldInArrow)
    assert held(Held, [Held("a"), Held("b")]) == (Held("a"), Held("b"))
