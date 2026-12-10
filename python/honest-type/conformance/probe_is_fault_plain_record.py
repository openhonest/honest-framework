# scenario: is_fault answers no for a record with neither field
# inherits: hd=python/honest-type/honest-type.hd::is_fault -> feature=specs/features/honest-type.feature::is_fault answers no for a record with neither field
from types import MappingProxyType

from honest_type import is_fault

_VALUES = ({}, {"x": "1"}, {"problem": "p", "remedy": "r"}, {"err": {"code": "x"}}, {"ok": 1}, MappingProxyType({}))


def probe_is_fault_plain_record():
    return [f"{value!r} was recognized" for value in filter(lambda value: is_fault(value) is not False, _VALUES)]
