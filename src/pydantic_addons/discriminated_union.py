"""
DiscriminatedUnion[A, B, ...]: a union whose value is written with a tag, which says which member it is of:

    {"t": tag, "v": value}

So members which are written alike, as two classes of the same fields are, are told apart when read. The tags are
those of tags.tag.

It is Annotated[A | B, DISCRIMINATED], so whatever reads annotations finds the marker in the metadata, and the
members in the union. pydantic is one such, which the marker tells how to read and write it.
"""

from operator import itemgetter
from typing import TYPE_CHECKING, Annotated, Any, Union, get_args, get_origin

from .tags import tag


class DiscriminatedMarker:
    """Annotated metadata marking a union as discriminated"""

    def __repr__(self) -> str:
        return "Discriminated"

    def __get_pydantic_core_schema__(self, source: Any, handler: Any) -> Any:
        # Here, so that pydantic is imported only if it asks
        from pydantic_core import core_schema as cs

        members = get_args(source)
        tags = [tag(member) for member in members]
        if len(set(tags)) < len(tags):
            raise TypeError(
                f"The members of DiscriminatedUnion{list(members)} do not each have a tag of their own: {tags}"
            )
        tagged = cs.tagged_union_schema(
            {
                name: cs.typed_dict_schema(
                    {
                        "t": cs.typed_dict_field(cs.str_schema()),
                        "v": cs.typed_dict_field(handler.generate_schema(member)),
                    },
                    extra_behavior="forbid",
                )
                for member, name in zip(members, tags, strict=True)
            },
            "t",
        )

        # The tag of a value is that of the member whose class it is of: exactly, as a subclass is another type,
        # with a tag of its own
        by_class: dict[Any, str] = {}
        for member, name in zip(members, tags, strict=True):
            by_class.setdefault(_class(member), name)

        def with_tag(value: Any) -> dict[str, Any]:
            if name := by_class.get(type(value)):
                return {"t": name, "v": value}
            if type(value) is int and float in by_class:
                # An int is the float it is, where it may not be an int
                return {"t": by_class[float], "v": float(value)}
            raise TypeError(
                f"{value!r} is of no member of DiscriminatedUnion{list(members)}"
            )

        read = cs.no_info_after_validator_function(itemgetter("v"), tagged)
        return cs.json_or_python_schema(
            json_schema=read,
            # In Python, also a value of a member, as itself
            python_schema=cs.union_schema(
                [read, handler(source)], mode="left_to_right"
            ),
            serialization=cs.plain_serializer_function_ser_schema(
                with_tag, return_schema=tagged
            ),
        )


def _class(member: Any) -> Any:
    """The class whose instances are values of a member: that annotated, or which a generic is of"""
    while get_origin(member) is Annotated:
        member = get_args(member)[0]
    return get_origin(member) or member


DISCRIMINATED = DiscriminatedMarker()

if TYPE_CHECKING:
    # For type checkers, a union of its members
    DiscriminatedUnion = Union
else:

    class DiscriminatedUnion:
        """A union written as {"t": tag, "v": value}, the tag naming the member's type"""

        def __class_getitem__(cls, params):
            if not isinstance(params, tuple) or len(params) < 2:
                raise TypeError("DiscriminatedUnion needs at least two types")
            return Annotated[Union[params], DISCRIMINATED]  # noqa: UP007
