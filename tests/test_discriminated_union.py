"""A DiscriminatedUnion: as an annotation, and as pydantic reads and writes it"""

import datetime as dt
import json
import warnings
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from typing import Annotated, Any, Union, get_args, get_origin

import pytest
from pydantic import BaseModel, ConfigDict, TypeAdapter, ValidationError
from pydantic_core import PydanticSerializationError

from pydantic_addons import (
    AS_STRUCT,
    DISCRIMINATED,
    DiscriminatedMarker,
    DiscriminatedUnion,
    Shared,
    tagged,
)


@dataclass(frozen=True)
class Cash:
    amount: float


@dataclass(frozen=True)
class Bond:
    amount: float


@tagged("swap.v1")
@dataclass(frozen=True)
class Swap:
    legs: tuple[DiscriminatedUnion[Cash, Bond], ...]


class Side(Enum):
    BUY = "buy"
    SELL = "sell"


class Loan(BaseModel):
    amount: float


@dataclass(frozen=True)
class Trade:
    instrument: DiscriminatedUnion[Cash, Bond, Swap]
    either: DiscriminatedUnion[int, str, Side, Loan] | None = None


@dataclass
class Node:
    """Which holds its own class"""

    name: str
    next: "DiscriminatedUnion[Node, int] | None" = None


def test_it_is_a_union_with_the_marker():
    union = DiscriminatedUnion[Cash, Bond]
    assert get_origin(union) is Annotated
    members, marker = get_args(union)
    assert get_args(members) == (Cash, Bond) and marker is DISCRIMINATED
    assert isinstance(marker, DiscriminatedMarker) and repr(marker) == "Discriminated"
    # Of two types, at the least
    for one in (Cash, (Cash,)):
        with pytest.raises(TypeError, match="needs at least two types"):
            DiscriminatedUnion[one]


def test_pydantic_writes_and_reads_it_with_its_tag():
    adapter = TypeAdapter(Trade)
    module = Cash.__module__
    for trade, written in (
        (Trade(Cash(1.5)), {"t": f"{module}.Cash", "v": {"amount": 1.5}}),
        # Which is written as Cash is, but for its tag
        (Trade(Bond(1.5)), {"t": f"{module}.Bond", "v": {"amount": 1.5}}),
        # By the tag it was given, and each of those within it by its own
        (
            Trade(Swap((Cash(1.0), Bond(2.0)))),
            {
                "t": "swap.v1",
                "v": {
                    "legs": [
                        {"t": f"{module}.Cash", "v": {"amount": 1.0}},
                        {"t": f"{module}.Bond", "v": {"amount": 2.0}},
                    ]
                },
            },
        ),
    ):
        text = adapter.dump_json(trade)
        assert json.loads(text) == {"instrument": written, "either": None}
        assert adapter.validate_json(text) == trade
        # And as what Python holds
        assert adapter.dump_python(trade)["instrument"]["t"] == written["t"]
        assert adapter.validate_python(adapter.dump_python(trade)) == trade
        assert adapter.validate_python(adapter.dump_python(trade, mode="json")) == trade


@pytest.mark.parametrize(
    ("value", "written"),
    [
        (5, {"t": "int", "v": 5}),
        ("5", {"t": "str", "v": "5"}),
        (Side.SELL, {"t": f"{Side.__module__}.Side", "v": "sell"}),
        (Loan(amount=2.0), {"t": f"{Loan.__module__}.Loan", "v": {"amount": 2.0}}),
    ],
)
def test_members_which_are_not_dataclasses(value, written):
    adapter = TypeAdapter(Trade)
    trade = Trade(Cash(1.0), value)
    text = adapter.dump_json(trade)
    assert json.loads(text)["either"] == written
    read = adapter.validate_json(text)
    assert read == trade and type(read.either) is type(value)


def test_the_entries_may_be_in_either_order():
    adapter = TypeAdapter(DiscriminatedUnion[Cash, Bond])
    text = f'{{"v": {{"amount": 2}}, "t": "{Bond.__module__}.Bond"}}'
    assert adapter.validate_json(text) == Bond(2.0)


@pytest.mark.parametrize(
    "text",
    [
        # As a member is written with no tag
        '{"amount": 1.5}',
        '{"t": "no.Such", "v": {"amount": 1.5}}',
        '{"t": "TAG", "v": {"amount": "x"}}',
        '{"t": "TAG"}',
        '{"v": {"amount": 1.5}}',
        '{"t": "TAG", "v": {"amount": 1.5}, "w": 1}',
        "1.5",
    ],
)
def test_what_is_not_one_is_not_read(text):
    adapter = TypeAdapter(DiscriminatedUnion[Cash, Bond])
    with pytest.raises(ValidationError):
        adapter.validate_json(text.replace("TAG", f"{Cash.__module__}.Cash"))


def test_in_python_a_value_of_a_member_is_itself():
    adapter = TypeAdapter(DiscriminatedUnion[Cash, Bond, int])
    bond = Bond(1.0)
    assert adapter.validate_python(bond) is bond
    assert adapter.validate_python(3) == 3
    with pytest.raises(ValidationError):
        adapter.validate_python("x")


def test_in_python_what_a_member_is_made_from_is_not_one():
    adapter = TypeAdapter(DiscriminatedUnion[Cash, Bond, int])
    # Which either class may be made from
    for value in ({"amount": 1.5}, {"t": "int"}, [1.5], None):
        with pytest.raises(ValidationError):
            adapter.validate_python(value)
    tagged = {"t": f"{Bond.__module__}.Bond", "v": {"amount": 1.5}}
    assert adapter.validate_python(tagged) == Bond(1.5)


def test_as_a_struct():
    """Of a field for each member, of which one is not null: as it is where there are no unions"""
    adapter = TypeAdapter(Trade)
    cash, bond, swap = (
        f"{Cash.__module__}.{name}" for name in ("Cash", "Bond", "Swap")
    )
    trade = Trade(Swap((Cash(1.0), Bond(2.0))), 5)
    struct = {
        "instrument": {
            "swap.v1": {"legs": [{cash: {"amount": 1.0}}, {bond: {"amount": 2.0}}]}
        },
        "either": {"int": 5},
    }
    context = {AS_STRUCT: True}
    assert swap != "swap.v1"
    assert adapter.dump_python(trade, mode="json", context=context) == struct
    assert json.loads(adapter.dump_json(trade, context=context)) == struct
    # As it is tagged, unless asked
    for other in (None, {}, {AS_STRUCT: False}, "context"):
        written = adapter.dump_python(trade, mode="json", context=other)
        assert written["either"] == {"t": "int", "v": 5}

    # Read, of what Python holds, with the fields of its other members: which are null
    read = {
        "instrument": {
            cash: None,
            bond: None,
            "swap.v1": {
                "legs": (
                    {cash: {"amount": 1.0}, bond: None},
                    {cash: None, bond: {"amount": 2.0}},
                )
            },
        },
        "either": {"int": 5, "str": None},
    }
    assert adapter.validate_python(read) == trade
    assert adapter.validate_python(struct) == trade
    # An int is the float it is, here too
    real = TypeAdapter(DiscriminatedUnion[float, str])
    assert real.dump_python(1, context=context) == {"float": 1.0}
    assert type(real.validate_python({"float": 1, "str": None})) is float
    # One field is not null, and it is a member's
    for value in (
        {"float": 1.0, "str": "a"},
        {"float": None, "str": None},
        {"float": 1.0, "int": None},
        {"float": "a"},
    ):
        with pytest.raises(ValidationError):
            real.validate_python(value)
    # Nor is it read as a struct from JSON, in which it is tagged
    with pytest.raises(ValidationError):
        real.validate_json('{"float": 1.0}')


def test_a_value_is_to_be_of_a_member_exactly():
    class Senior(Bond):
        pass

    adapter: TypeAdapter[Any] = TypeAdapter(DiscriminatedUnion[Cash, Bond, int])
    with warnings.catch_warnings():
        # Which pydantic gives of a value it writes as whatever it is
        warnings.simplefilter("error")
        # A subclass is another type, with a tag of its own: and a bool is not an int
        for value in (Senior(1.0), True, "x", None):
            with pytest.raises(PydanticSerializationError, match="is of no member"):
                adapter.dump_json(value)
        # But an int is the float it is, where it may not be an int
        real: TypeAdapter[Any] = TypeAdapter(DiscriminatedUnion[float, str])
        assert real.dump_json(1) == b'{"t":"float","v":1.0}'
        assert adapter.dump_json(1) == b'{"t":"int","v":1}'


def test_members_are_to_have_tags_of_their_own():
    @tagged(f"{Cash.__module__}.Cash")
    @dataclass
    class Other:
        amount: float

    with pytest.raises(TypeError, match="do not each have a tag of their own"):
        TypeAdapter(DiscriminatedUnion[Cash, Other])

    # Nor if one is given the tag of another after the union is made: which is found when a value is first read
    @dataclass
    class Late:
        amount: float

    adapter = TypeAdapter(DiscriminatedUnion[Cash, Late])
    tagged(f"{Cash.__module__}.Cash")(Late)
    with pytest.raises(TypeError, match="do not each have a tag of their own"):
        adapter.validate_json('{"t": "x", "v": {"amount": 1.5}}')


def test_a_class_may_be_given_its_tag_after_what_holds_it_is_defined():
    @dataclass(frozen=True)
    class Late:
        amount: float

    @dataclass(frozen=True)
    class Holder:
        held: DiscriminatedUnion[Late, int]

    adapter = TypeAdapter(Holder)
    tagged("late.v1")(Late)
    holder = Holder(Late(1.5))
    text = adapter.dump_json(holder)
    assert json.loads(text) == {"held": {"t": "late.v1", "v": {"amount": 1.5}}}
    assert adapter.validate_json(text) == holder
    struct = {"held": {"late.v1": {"amount": 1.5}}}
    assert adapter.dump_python(holder, context={AS_STRUCT: True}) == struct
    assert adapter.validate_python(struct) == holder
    described = adapter.json_schema()["properties"]["held"]["oneOf"][0]
    assert described["properties"]["t"]["const"] == "late.v1"
    # The tags are kept once a value has been read or written
    tagged("late.v2")(Late)
    assert adapter.dump_json(holder) == text


def test_json_schema_is_of_the_tags_as_they_are_when_it_is_asked_for():
    @dataclass(frozen=True)
    class Late:
        amount: float

    adapter = TypeAdapter(DiscriminatedUnion[Late, int])
    tagged("late.v1")(Late)
    first = adapter.json_schema()["oneOf"][0]
    assert first["properties"]["t"]["const"] == "late.v1"


def test_a_class_which_holds_itself():
    adapter = TypeAdapter(Node)
    node = Node("a", Node("b", 3))
    text = adapter.dump_json(node)
    assert json.loads(text)["next"]["v"]["next"] == {"t": "int", "v": 3}
    assert adapter.validate_json(text) == node


class _Size:
    __tag__ = "int8"


Int8 = Annotated[int, _Size()]


def test_with_other_annotations():
    unions: tuple[Any, ...] = (
        Shared[DiscriminatedUnion[Cash, Bond]],
        DiscriminatedUnion[Shared[Cash], Bond],
        Union[DiscriminatedUnion[Cash, Bond], None],  # noqa: UP007
    )
    for union in unions:
        adapter = TypeAdapter(union)
        text = adapter.dump_json(Bond(1.0))
        assert json.loads(text)["t"] == f"{Bond.__module__}.Bond"
        assert adapter.validate_json(text) == Bond(1.0)
    # A member's tag is that of its annotation, if it has one
    sized = TypeAdapter(DiscriminatedUnion[Int8, dt.date, Decimal])
    assert sized.dump_json(5) == b'{"t":"int8","v":5}'
    assert sized.dump_json(Decimal("1.50")) == b'{"t":"decimal","v":"1.50"}'
    assert sized.validate_json('{"t": "date", "v": "2026-01-02"}') == dt.date(
        2026, 1, 2
    )


type Price = Annotated[Decimal, "of two places"]


def test_a_member_named_by_a_type_statement():
    adapter = TypeAdapter(DiscriminatedUnion[Price, int])
    assert adapter.dump_json(Decimal("1.50")) == b'{"t":"decimal","v":"1.50"}'
    assert adapter.validate_json('{"t":"decimal","v":"1.50"}') == Decimal("1.50")


def test_members_are_read_and_written_as_what_holds_them_is():
    class Held(BaseModel):
        model_config = ConfigDict(
            ser_json_bytes="base64", val_json_bytes="base64", strict=True
        )
        either: DiscriminatedUnion[bytes, int]

    text = Held(either=b"\x00").model_dump_json()
    assert text == '{"either":{"t":"bytes","v":"AA=="}}'
    assert Held.model_validate_json(text).either == b"\x00"
    # Nor is an int read from a string, as it would be were it not strict
    with pytest.raises(ValidationError):
        Held.model_validate_json('{"either":{"t":"int","v":"5"}}')
    lax = TypeAdapter(DiscriminatedUnion[bytes, int])
    assert lax.validate_json('{"t":"int","v":"5"}') == 5


def test_json_schema():
    adapter: TypeAdapter[Any] = TypeAdapter(DiscriminatedUnion[Cash, int])
    for mode in ("validation", "serialization"):
        schema = adapter.json_schema(mode=mode)
        # Each member with its tag, which says which it is
        assert schema["discriminator"]["propertyName"] == "t", mode
        first, second = schema["oneOf"]
        assert first["properties"]["t"]["const"] == f"{Cash.__module__}.Cash"
        assert first["properties"]["v"] == {"$ref": "#/$defs/Cash"}
        assert second["properties"]["t"]["const"] == "int"
        assert second["properties"]["v"]["type"] == "integer"
        assert first["required"] == second["required"] == ["t", "v"]
