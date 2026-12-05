"""
HeldInArrow: a class whose objects may be held as Arrow tables, and made of them.

It is a protocol, which a class is of by having its two methods: so that what holds objects in tables, as a store of
them does, asks a class to hold its own, without knowing what makes it able to. Those of dataclass-native are of it.
"""

from collections.abc import Mapping, Sequence
from typing import Any, Protocol, Self, runtime_checkable


@runtime_checkable
class HeldInArrow(Protocol):
    """
    Its objects are a table: a row for each, and a column for each field. An object which they share, by a Shared
    field, is a row of the table of its own class, and the field holds the number of that row: so it is held once,
    however many share it. The tables of the classes shared are by tag, as tag() gives of each.

    A table is pyarrow's, or of whatever else has Arrow's PyCapsule interface. What its columns are of, beyond this,
    is for the class to say.
    """

    @classmethod
    def __arrow_tables__(
        cls, objects: Sequence[Self]
    ) -> tuple[Any, Mapping[str, Any]]:
        """
        The table of the objects, and by its tag that of each class which they may share: whether or not any
        object of it is shared, so that the tables of no objects say how any are held
        """
        ...

    @classmethod
    def __from_arrow_tables__(
        cls, root: Any, shared: Mapping[str, Any], given: Mapping[str, Sequence[Any]]
    ) -> Sequence[Self]:
        """
        The objects which a table holds, given the tables of the classes which they share.

        :param root: Their table, as __arrow_tables__ gives it
        :param shared: By tag, the tables of the classes which they share
        :param given: By tag, objects which have been made of rows of those tables: each where its row is, or None
            where that is to be read. One given is the object of its row, which is not read: so a table may be left
            out of shared, if the object of each of its rows which is referred to is given
        """
        ...
