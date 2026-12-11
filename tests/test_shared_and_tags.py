"""Shared, the tags of types, and that none of it needs pydantic"""

import datetime as dt
import subprocess
import sys
import textwrap
import uuid
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from typing import Annotated, Literal, get_args, get_origin

from pydantic import BaseModel, TypeAdapter

import pydantic_addons
from pydantic_addons import SHARED, Shared, SharedMarker, tag, tagged


@dataclass(frozen=True)
class Party:
    name: str


@dataclass(frozen=True)
class Trade:
    party: Shared[Party]
    others: tuple[Shared[Party], ...] = ()
    broker: Shared[Party] | None = None


def test_shared_is_its_type_with_the_marker():
    assert get_origin(Shared[Party]) is Annotated
    assert get_args(Shared[Party]) == (Party, SHARED)
    assert isinstance(SHARED, SharedMarker) and repr(SHARED) == "Shared"


def test_to_pydantic_shared_is_the_value():
    adapter = TypeAdapter(Trade)
    party = Party("Acme")
    trade = Trade(party, (party, party), party)
    text = adapter.dump_json(trade)
    # Written wherever it is held
    assert text.count(b'{"name":"Acme"}') == 4
    assert adapter.validate_json(text) == trade
    assert adapter.validate_python(trade).party is party


def test_tags():
    class Side(Enum):
        BUY = 1

    @tagged("party.v1")
    class Named(Party):
        pass

    class Derived(Named):
        pass

    class Model(BaseModel):
        pass

    class Other:
        pass

    plain = {
        bool: "bool",
        int: "int",
        float: "float",
        str: "str",
        bytes: "bytes",
        dt.date: "date",
        dt.time: "time",
        dt.datetime: "datetime",
        dt.timedelta: "timedelta",
        uuid.UUID: "uuid",
        Decimal: "decimal",
    }
    for tp, name in plain.items():
        assert tag(tp) == name
    # A dataclass, an enum and a model are a program's own, so are named with their module
    assert tag(Party) == f"{__name__}.Party"
    assert tag(Side) == f"{__name__}.test_tags.<locals>.Side"
    assert tag(Model) == f"{__name__}.test_tags.<locals>.Model"
    # That given: which a subclass, being another type, does not have
    assert tag(Named) == "party.v1"
    assert tag(Derived).endswith(".Derived")
    # What a class says its own is: which may be worked out of the class, and is not if it gives no text
    names: dict[type, str] = {}

    class Registered:
        def __get__(self, obj, cls) -> str | None:
            return names.get(cls)

    @dataclass
    class Says:
        __tag__ = Registered()

    class SaysToo(Says):
        pass

    names[Says] = "says"
    assert tag(Says) == "says" and tag(SaysToo).endswith(".SaysToo")
    # That given by @tagged is before it
    assert tag(tagged("given")(Says)) == "given"
    # Nor is a property, which gives the tag of an object and not of its class
    sizes = type("Sizes", (), {"__tag__": property(lambda self: "uint8")})
    assert tag(sizes) == "sizes"
    # Of what is annotated, unless an annotation has its own
    sized = type("Size", (), {"__tag__": "uint8"})()
    assert tag(Shared[Party]) == tag(Party)
    assert tag(Annotated[int, "other", sized]) == "uint8"
    # And anything else by its name: a class which is none of those, and what is not a class
    assert tag(Other) == "other" and tag(tuple[int, ...]) == "tuple"
    assert tag(Literal[1]) == "literal"


def test_pydantic_is_not_imported():
    script = """
        import sys
        from dataclasses import dataclass
        from pydantic_addons import DiscriminatedUnion, Shared, tag, tagged

        @tagged("a")
        @dataclass
        class A:
            b: "DiscriminatedUnion[A, int] | None" = None
            c: Shared[int] = 0

        assert tag(A) == "a"
        print([name for name in sys.modules if name.startswith("pydantic") and name != "pydantic_addons"
               and not name.startswith("pydantic_addons.")])
    """
    result = subprocess.run(
        [sys.executable, "-c", textwrap.dedent(script)],
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout.strip() == "[]"


def test_version():
    assert pydantic_addons.__version__
