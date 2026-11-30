"""
DiscriminatedUnion[A, B, ...]: a union whose value is written with a tag, which says which member it is of:

    {"t": tag, "v": value}

So members which are written alike, as two classes of the same fields are, are told apart when read. The tags are
those of tags.tag.

Where there are no unions, as in Arrow and so Parquet, it is instead a struct of a field for each member, named by
its tag, of which one is not null:

    {tag: value}

Which pydantic writes if its context has AS_STRUCT, and reads, of what Python holds, without being asked.

It is Annotated[A | B, DISCRIMINATED], so whatever reads annotations finds the marker in the metadata, and the
members in the union. pydantic is one such, which the marker tells how to read and write it.
"""

from operator import methodcaller
from typing import (
    TYPE_CHECKING,
    Annotated,
    Any,
    TypeAliasType,
    Union,
    get_args,
    get_origin,
)

from .tags import tag

AS_STRUCT = "pydantic_addons.as_struct"
"""In the context given to pydantic when it writes: that a DiscriminatedUnion is to be written as a struct"""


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
        schemas = [handler.generate_schema(member) for member in members]

        def tagged(entries: Any, field: Any) -> dict[str, Any]:
            return {
                name: entries(
                    {"t": field(cs.literal_schema([name])), "v": field(schema)},
                    extra_behavior="forbid",
                )
                for name, schema in zip(tags, schemas, strict=True)
            }

        # Read as the fields of a model are, which have the configuration of what holds them: as those of a
        # typed dict, which has its own, do not. So that bytes, say, are read as the model reads them
        read = cs.no_info_after_validator_function(
            _value,
            cs.tagged_union_schema(tagged(cs.model_fields_schema, cs.model_field), "t"),
        )

        # The tag of a value is that of the member whose class it is of: exactly, as a subclass is another type,
        # with a tag of its own
        by_class: dict[Any, str] = {}
        for member, name in zip(members, tags, strict=True):
            by_class.setdefault(_class(member), name)

        def with_tag(value: Any, info: Any) -> dict[str, Any]:
            name = by_class.get(type(value))
            if name is None:
                if type(value) is not int or float not in by_class:
                    raise TypeError(
                        f"{value!r} is of no member of DiscriminatedUnion{list(members)}"
                    )
                # An int is the float it is, where it may not be an int
                name, value = by_class[float], float(value)
            if isinstance(info.context, dict) and info.context.get(AS_STRUCT):
                return {name: value}
            return {"t": name, "v": value}

        # Each as it is written: or all as a struct, which has no entry "t"
        written = tagged(cs.typed_dict_schema, cs.typed_dict_field) | {
            "": cs.typed_dict_schema(
                {
                    name: cs.typed_dict_field(schema, required=False)
                    for name, schema in zip(tags, schemas, strict=True)
                }
            )
        }

        def from_struct(value: Any) -> Any:
            if isinstance(value, dict) and value and by_tag.issuperset(value):
                held = [(k, v) for k, v in value.items() if v is not None]
                if len(held) != 1:
                    raise ValueError(
                        "One field of the struct of a DiscriminatedUnion is not null"
                    )
                return {"t": held[0][0], "v": held[0][1]}
            return value

        def of_a_member(value: Any) -> Any:
            # Not what one may be made from: which may be what another is made from too
            if not isinstance(value, classes):
                # A ValueError, which pydantic takes for what is not valid
                raise ValueError("Not of a member of the union, nor tagged")  # noqa: TRY004
            return value

        by_tag = frozenset(tags)
        classes = tuple(cls for cls in by_class if isinstance(cls, type))
        return cs.json_or_python_schema(
            json_schema=read,
            # Of what Python holds: also as a struct, and a value of a member as itself
            python_schema=cs.union_schema(
                [
                    cs.no_info_before_validator_function(from_struct, read),
                    cs.no_info_before_validator_function(of_a_member, handler(source)),
                ],
                mode="left_to_right",
            ),
            serialization=cs.plain_serializer_function_ser_schema(
                with_tag,
                info_arg=True,
                return_schema=cs.tagged_union_schema(
                    written, methodcaller("get", "t", "")
                ),
            ),
        )

    def __get_pydantic_json_schema__(self, schema: Any, handler: Any) -> Any:
        # As it is read from JSON, which is as it is written
        return handler(schema["json_schema"])


def _value(read: tuple[dict[str, Any], Any, Any]) -> Any:
    """The value of what was read as fields: which are given with what else a model has"""
    return read[0]["v"]


def _class(member: Any) -> Any:
    """The class whose instances are values of a member: that annotated or named, or which a generic is of"""
    while True:
        if get_origin(member) is Annotated:
            member = get_args(member)[0]
        elif isinstance(member, TypeAliasType):
            member = member.__value__
        else:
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
