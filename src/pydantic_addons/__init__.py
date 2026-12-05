"""
Annotations which pydantic reads and writes, without depending on it: to a type checker each is the type it
annotates, and pydantic is imported only when it asks one how to read and write it. And what else libraries which
read them share: the tags of types, frozendict, and HeldInArrow, of a class whose objects may be held as Arrow
tables.
"""

from ._version import __version__
from .discriminated_union import (
    AS_STRUCT,
    DISCRIMINATED,
    DiscriminatedMarker,
    DiscriminatedUnion,
)
from .frozen_dict import frozendict
from .held_in_arrow import HeldInArrow
from .shared import SHARED, Shared, SharedMarker
from .tags import tag, tagged

__all__ = [
    "AS_STRUCT",
    "DISCRIMINATED",
    "SHARED",
    "DiscriminatedMarker",
    "DiscriminatedUnion",
    "HeldInArrow",
    "Shared",
    "SharedMarker",
    "__version__",
    "frozendict",
    "tag",
    "tagged",
]
