"""
frozendict: a dict which cannot be changed, and so may be hashed. It is Python's own, from 3.15, which is not a dict.
Before that it is that of the frozendict package, which is one: or rather a subclass of it which tells pydantic how to
read and write it, as pydantic does Python's own without being told. So a field is declared the same whichever it is:
frozendict[K, V].

pydantic validates any mapping as a dict of those keys and values, and makes a frozendict of it; and writes it as a
dict. But that written to Python, and not to JSON, Python's own is still a frozendict; and only that is refused a
dict where pydantic is strict.
"""

import sys
from typing import Any, get_args

if sys.version_info >= (3, 15):
    from builtins import frozendict
else:
    from frozendict import frozendict as _frozendict

    class frozendict[K, V](_frozendict[K, V]):
        """A dict which cannot be changed, and so may be hashed: Python's own, from 3.15"""

        @classmethod
        def __get_pydantic_core_schema__(cls, source: Any, handler: Any) -> Any:
            # Here, so that pydantic is imported only if it asks
            from pydantic_core import core_schema as cs

            key, value = map(handler.generate_schema, get_args(source) or (Any, Any))
            return cs.no_info_after_validator_function(cls, cs.dict_schema(key, value))
