"""frozendict: which pydantic reads and writes, whichever it is"""

import builtins
import copy
import pickle
from collections.abc import Mapping
from dataclasses import dataclass
from typing import get_args, get_origin

import pytest
from pydantic import BaseModel, TypeAdapter, ValidationError

from pydantic_addons import frozendict


@dataclass(frozen=True)
class Limits:
    by_desk: frozendict[str, int] = frozendict()


class LimitsModel(BaseModel):
    by_desk: frozendict[str, int] = frozendict()


def test_is_pythons_own_where_it_has_one():
    assert getattr(builtins, "frozendict", frozendict) is frozendict


def test_is_a_mapping_which_is_hashed_and_not_changed():
    limits = frozendict({"rates": 1})
    assert isinstance(limits, Mapping) and limits == {"rates": 1}
    assert hash(limits) == hash(frozendict({"rates": 1}))
    with pytest.raises((TypeError, AttributeError)):
        limits["rates"] = 2  # pyright: ignore[reportIndexIssue]
    assert get_origin(frozendict[str, int]) is frozendict
    assert get_args(frozendict[str, int]) == (str, int)


def test_what_is_made_of_one_is_one():
    limits = frozendict({"rates": 1})
    more = limits | {"credit": 2}
    assert type(more) is frozendict and more == {"rates": 1, "credit": 2}
    for copied in (copy.deepcopy(limits), pickle.loads(pickle.dumps(limits))):
        assert type(copied) is frozendict and copied == limits


@pytest.mark.parametrize("cls", [Limits, LimitsModel])
def test_validated_as_a_dict_is(cls):
    adapter = TypeAdapter(cls)
    for given in ({"rates": "1"}, frozendict({"rates": 1})):
        limits = adapter.validate_python({"by_desk": given})
        assert type(limits.by_desk) is frozendict and limits.by_desk == {"rates": 1}
    with pytest.raises(ValidationError, match="by_desk.rates"):
        adapter.validate_python({"by_desk": {"rates": "many"}})
    with pytest.raises(ValidationError, match="by_desk"):
        adapter.validate_python({"by_desk": [1]})


@pytest.mark.parametrize("cls", [Limits, LimitsModel])
def test_written_as_a_dict_is(cls):
    adapter = TypeAdapter(cls)
    limits = cls(by_desk=frozendict({"rates": 1}))
    assert adapter.dump_python(limits) == {"by_desk": {"rates": 1}}
    written = adapter.dump_json(limits)
    assert written == b'{"by_desk":{"rates":1}}'
    assert adapter.validate_json(written) == limits
    # With its default, which pydantic writes too
    assert adapter.json_schema()["properties"]["by_desk"] == {
        "additionalProperties": {"type": "integer"},
        "default": {},
        "title": "By Desk",
        "type": "object",
    }


def test_of_any_keys_and_values():
    assert TypeAdapter(frozendict).validate_python({1: "a"}) == frozendict({1: "a"})


def test_frozen_dataclass_of_one_is_hashed():
    limits = TypeAdapter(Limits).validate_python({"by_desk": {"rates": 1}})
    assert hash(limits) == hash(Limits(frozendict({"rates": 1})))
