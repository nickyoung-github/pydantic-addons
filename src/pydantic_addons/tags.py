"""
The tag which names a type, where what is written of a value says which type it is of: as a DiscriminatedUnion
has it.
"""

import datetime as dt
import uuid
from collections.abc import Callable
from decimal import Decimal
from typing import Annotated, Any, TypeAliasType, get_args, get_origin
from weakref import WeakKeyDictionary

# Those whose tag is their name, in lower case
_PLAIN = frozenset(
    {
        bool,
        int,
        float,
        str,
        bytes,
        dt.date,
        dt.time,
        dt.datetime,
        dt.timedelta,
        uuid.UUID,
        Decimal,
    }
)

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

    - bool, int, float, str, bytes, date, time, datetime, timedelta, UUID and Decimal: the name, in lower case
    - A class which was given one by @tagged: that
    - Any other class, so an enum: its module and qualified name, as "trades.Bond"
    - Annotated[T, ...]: the __tag__ of the first of its metadata which has one, as an annotation of a size of int
      may: else the tag of T
    - A name given to a type, by a type statement: the tag of that type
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
        if tp in _PLAIN:
            return tp.__name__.lower()
        return _given.get(tp) or f"{tp.__module__}.{tp.__qualname__}"
    # Not a class: as tuple[int, ...] is not
    return str(tp)
