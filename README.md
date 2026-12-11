# pydantic-addons

Annotations for the fields of dataclasses and models, which [pydantic](https://docs.pydantic.dev) reads and
writes, and which do not depend on it. To a type checker each is the type it annotates. pydantic is imported only
when it asks an annotation how to read and write it, so a library may use them, and read them for itself, whether
or not pydantic is installed: as [dataclass-native](https://github.com/nickyoung-github/dataclass-native) does.

```
pip install pydantic-addons
```

Python 3.13 or later.

## Contents

- [DiscriminatedUnion](#discriminatedunion)
  - [As a struct](#as-a-struct)
  - [Tags](#tags)
- [Shared](#shared)
- [frozendict](#frozendict)
- [HeldInArrow](#heldinarrow)
- [Reading the annotations](#reading-the-annotations)
- [Development](#development)

## DiscriminatedUnion

A union whose value is written with a tag, which says which member it is of. So members which are written alike
are told apart when read: as two classes of the same fields are not, by a plain union.

```python
from dataclasses import dataclass

from pydantic import TypeAdapter
from pydantic_addons import DiscriminatedUnion


@dataclass(frozen=True)
class Cash:
    amount: float


@dataclass(frozen=True)
class Bond:
    amount: float


@dataclass(frozen=True)
class Trade:
    instrument: DiscriminatedUnion[Cash, Bond]


adapter = TypeAdapter(Trade)
adapter.dump_json(Trade(Bond(1.5)))
# b'{"instrument":{"t":"trades.Bond","v":{"amount":1.5}}}'
adapter.validate_json('{"instrument":{"t":"trades.Bond","v":{"amount":1.5}}}')
# Trade(instrument=Bond(amount=1.5))
```

- It is written as `{"t": tag, "v": value}`, and read from that with its entries in either order. In Python, a
  value of a member is also validated as itself: but not what one may be made from, as a `dict` of its fields,
  which another may be made from too.
- A value is to be of a member exactly. A subclass of a member's is another type, with a tag of its own, so is
  not written unless it is itself a member: nor is a `bool` as an `int`. An `int` is written as the `float` it
  is, where it may not be an `int`.
- The members are to have tags of their own.

### As a struct

Arrow, and so Parquet, has no union which most tools read. There a union is a struct with a field for each
member, named by its tag, of which one is not null. pydantic writes it so if its context has `AS_STRUCT`:

```python
from pydantic_addons import AS_STRUCT

adapter.dump_python(Trade(Bond(1.5)), context={AS_STRUCT: True})
# {'instrument': {'trades.Bond': {'amount': 1.5}}}
```

And it reads one, of what Python holds, without being asked: with the fields of the other members, which are
null, or without them.

```python
adapter.validate_python(
    {"instrument": {"trades.Cash": None, "trades.Bond": {"amount": 1.5}}}
)
# Trade(instrument=Bond(amount=1.5))
```

JSON is always `{"t": tag, "v": value}`.

### Tags

| Type | Tag |
|---|---|
| a class given one by `@tagged` | that |
| any other class which has a `__tag__` that is text | that |
| any other dataclass, enum or pydantic model | its module and qualified name: `"trades.Bond"` |
| `Annotated[T, ...]` | the `__tag__` of the first of its metadata which has one: else the tag of `T` |
| a name given to a type, as `type Price = ...` | the tag of that type |
| anything else | its name, in lower case: `"int"`, `"datetime"`, `"uuid"` |

`tag(tp)` gives the tag of a type. Give a class a tag of its own so that it may be moved or renamed, and what
was written of it still be read:

```python
from pydantic_addons import tagged


@tagged("bond.v1")
@dataclass(frozen=True)
class Bond:
    amount: float
```

A subclass does not have the tag its base was given: it is another type.

A class may instead say its own tag, as `__tag__`. Its subclasses have it too, unless it is worked out of the
class: as by a descriptor which gives the name each class is registered under.

```python
class Registered:
    def __get__(self, obj, cls) -> str | None:
        return names.get(
            cls
        )  # None, of a class with no name: whose tag is then as of any other


class Instrument:
    __tag__ = Registered()
```

A union asks for the tags of its members when it first reads or writes a value, or is described by a JSON schema,
and keeps them. So a class may be given its tag after a class which holds it in a union is defined: as when
classes are registered under names once all are defined.

## Shared

`Shared[A]` says that the value is shared with whatever else holds it, not a copy of its own: `Shared[A]`,
`Shared[A | B]`, `Shared[A] | None`.

What that is, is for whatever reads the annotation to say. dataclass-native holds a shared object natively by a
pointer which counts its references, and writes it once for all that share it. To pydantic it is `A`: validated
and written as the value, wherever it is held.

## frozendict

`frozendict` is a dict which cannot be changed, and so may be hashed: Python's own from 3.15, and before that the
one of the [frozendict](https://pypi.org/project/frozendict) package, which is installed with this one. So a field
is declared the same whichever it is, and pydantic reads and writes it: any mapping is validated as a dict of those
keys and values is, and a frozendict made of it, and it is written as a dict is.

```python
from dataclasses import dataclass

from pydantic import TypeAdapter
from pydantic_addons import frozendict


@dataclass(frozen=True)
class Limits:
    by_desk: frozendict[str, int] = frozendict()


limits = TypeAdapter(Limits).validate_python({"by_desk": {"rates": "5"}})
# Limits(by_desk=frozendict({'rates': 5}))
hash(limits)  # As it is frozen, and so is all it holds
TypeAdapter(Limits).dump_json(limits)
# b'{"by_desk":{"rates":5}}'
```

The two are not the same type. Python's own is not a `dict`. The package's is one, and what is given here is a
subclass of it, which tells pydantic how to read and write it, as pydantic does Python's own without being told:
so one made by the package itself is not of it, but is equal to one which is. And pydantic differs a little
between them: written to Python, and not to JSON, Python's own is still a frozendict, where the other is a dict;
and only Python's own is refused a dict where pydantic is strict.

ruff does not know that one may be a default, as it cannot be changed, unless it is told:
`extend-immutable-calls = ["pydantic_addons.frozendict"]`, of `[tool.ruff.lint.flake8-bugbear]`.

## HeldInArrow

A protocol, of a class whose objects may be held as [Arrow](https://arrow.apache.org) tables, and made of them. A
class is of it by having its two methods: so that what holds objects in tables, as a store of them does, asks a
class to hold its own, without knowing what makes it able to. The classes of dataclass-native are of it.

```python
from pydantic_addons import HeldInArrow, tag

if issubclass(Trade, HeldInArrow):
    root, shared = Trade.__arrow_tables__(trades)
    parties = Party.__from_arrow_tables__(shared[tag(Party)], {}, {})
    Trade.__from_arrow_tables__(
        root, {}, {tag(Party): parties}
    )  # The trades, of those parties
```

- The objects are a table: a row for each, and a column for each field.
- An object which they share, by a `Shared` field, is a row of the table of its own class, and the field holds the
  number of that row. `__arrow_tables__` gives the table of each class which they may share, by its tag: whether
  or not any object of it is shared, so that the tables of no objects say how any are held.
- `__from_arrow_tables__` may be given objects which have been made of rows of those tables, by tag: each where
  its row is, or `None` where that is to be read. One given is the object of its row, which is not read: so what
  reads several tables which refer to the same objects has one object of each, and a table may be left out, if
  the object of each of its rows which is referred to is given.
- A table is pyarrow's, or of whatever else has Arrow's PyCapsule interface. What its columns are of, beyond this,
  is for the class to say.

## Reading the annotations

Each is `Annotated`, with a marker in its metadata: `DISCRIMINATED`, a `DiscriminatedMarker`, on the union of
the members, and `SHARED`, a `SharedMarker`, on the type.

```python
from typing import get_args

from pydantic_addons import DISCRIMINATED, SHARED, DiscriminatedUnion, Shared

get_args(DiscriminatedUnion[Cash, Bond])  # (Cash | Bond, DISCRIMINATED)
get_args(Shared[Cash])  # (Cash, SHARED)
```

## Development

```
uv sync
uv run pre-commit install
uv run pytest
```

A release is a tag `v1.2.3`, which is its version: the release workflow builds it and publishes it to PyPI.
