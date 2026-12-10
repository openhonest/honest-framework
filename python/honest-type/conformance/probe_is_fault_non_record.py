# scenario: is_fault answers no for a value that is not a record
# inherits: hd=python/honest-type/honest-type.hd::is_fault -> feature=specs/features/honest-type.feature::is_fault answers no for a value that is not a record
import sqlite3
from types import SimpleNamespace

from honest_type import is_fault


def _row(sql):
    """A real object with keys() that is not a Mapping, from a private in-memory database."""
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    row = connection.execute(sql).fetchone()
    connection.close()
    return row


_VALUES = (
    None, 0, 42, 1.5, True, False,
    "", "code", "is_err", "barcode-user", "plain",
    b"", b"code",
    [], ["code"], ["is_err"], [{"code": "x"}], ("code",), {"is_err"},
    SimpleNamespace(keys=lambda: ("code", "is_err")),
    _row("SELECT 'code' AS v"),
    _row("SELECT 'is_err' AS v"),
)


def probe_is_fault_non_record():
    return [f"{value!r} was recognized" for value in filter(lambda value: is_fault(value) is not False, _VALUES)]
