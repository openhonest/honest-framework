# scenario: is_fault recognizes a record by the presence of is_err
# inherits: hd=python/honest-type/honest-type.hd::is_fault -> feature=specs/features/honest-type.feature::is_fault recognizes a record by the presence of is_err
from types import MappingProxyType

from honest_type import is_fault

_VALUES = ({"is_err": True}, {"is_err": False}, MappingProxyType({"is_err": True}))


def probe_is_fault_tagged_record():
    return [f"{value!r} was not recognized" for value in filter(lambda value: is_fault(value) is not True, _VALUES)]
