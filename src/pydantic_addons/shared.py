"""
Shared[A]: the value is shared with whatever else holds it, not a copy of its own.

It is Annotated[A, SHARED], so whatever reads annotations finds the marker in the metadata, and says what being
shared is to it: as dataclass-native holds one natively by a pointer which counts its references, and writes it once
for all that share it. To pydantic, which the marker tells nothing, it is A: validated and written as the value.
"""

from typing import Annotated, TypeVar


class SharedMarker:
    """Annotated metadata marking a value as shared"""

    def __repr__(self) -> str:
        return "Shared"


SHARED = SharedMarker()

T = TypeVar("T")

Shared = Annotated[T, SHARED]
"""The value is shared, not copied: Shared[A], Shared[A | B], Shared[A] | None"""
