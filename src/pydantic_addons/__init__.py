"""
Annotations which pydantic reads and writes, without depending on it: to a type checker each is the type it
annotates, and pydantic is imported only when it asks one how to read and write it.
"""

from ._version import __version__
from .discriminated_union import (
    AS_STRUCT,
    DISCRIMINATED,
    DiscriminatedMarker,
    DiscriminatedUnion,
)
from .shared import SHARED, Shared, SharedMarker
from .tags import tag, tagged

__all__ = [
    "AS_STRUCT",
    "DISCRIMINATED",
    "SHARED",
    "DiscriminatedMarker",
    "DiscriminatedUnion",
    "Shared",
    "SharedMarker",
    "__version__",
    "tag",
    "tagged",
]
