"""
The tag which names a type, where what is written of a value says which type it is of: as a DiscriminatedUnion
has it.
"""

from collections.abc import Callable
from dataclasses import is_dataclass
from enum import Enum
from typing import Annotated, Any, TypeAliasType, get_args, get_origin
from weakref import WeakKeyDictionary

# The tag given to a class: not to its subclasses, each of which is a type of its own
_given: WeakKeyDictionary[type, str] = WeakKeyDictionary()


def tagged[C: type](name: str) -> Callable[[C], C]:
    """
    Gives a class the tag which names it, in place of its module and qualified name: so that it may be moved or
    renamed, and what was written of it still be read.
    """

    def decorate(cls: C) -> C:
        _given[cls] = name
        return cls

    return decorate


def tag(tp: Any) -> str:
    """
    The tag of a type:

    - A class which was given one by @tagged: that
    - Any other dataclass, enum or pydantic model: its module and qualified name, as "trades.Bond". These are a
      program's own, of which two may have the same name
    - Annotated[T, ...]: the __tag__ of the first of its metadata which has one, as an annotation of a size of int
      may: else the tag of T
    - A name given to a type, by a type statement: the tag of that type
    - Anything else: its name, in lower case, as "int", "datetime" and "uuid"
    """
    if isinstance(tp, TypeAliasType):
        return tag(tp.__value__)
    if get_origin(tp) is Annotated:
        inner, *metadata = get_args(tp)
        for item in metadata:
            if own := getattr(item, "__tag__", None):
                return own
        return tag(inner)
    if isinstance(tp, type):
        if given := _given.get(tp):
            return given
        if is_dataclass(tp) or issubclass(tp, Enum) or hasattr(tp, "model_fields"):
            return f"{tp.__module__}.{tp.__qualname__}"
    return getattr(tp, "__name__", str(tp)).lower()
