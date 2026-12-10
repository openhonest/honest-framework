# scenario: append_in_transaction answers a server fault when the read or the insert fails
# inherits: hd=python/honest-observe/honest-observe.hd::append_in_transaction -> feature=specs/features/honest-observe.feature::append_in_transaction answers a server fault when the read or the insert fails -> test=python/honest-observe/conformance/laws_append_in_transaction_fault_server.py::probe_append_in_transaction_fault_server
from types import SimpleNamespace


def _conn(fails_on):
    """A synthetic connection, no database: raise on the named statement, answer the rest."""
    def execute(statement, *_):
        if statement.lstrip().upper().startswith(fails_on):
            raise RuntimeError("synthetic failure")
        return SimpleNamespace(fetchone=lambda: (1,))

    return SimpleNamespace(execute=execute, commit=lambda: None)


from honest_observe import append_in_transaction

def _wrong(label, got, code, category):
    checks = (
        ("six fields", isinstance(got, dict) and set(got) == {"is_err", "code", "message", "category", "results", "detail"}),
        ("code", isinstance(got, dict) and got.get("code") == code),
        ("category", isinstance(got, dict) and got.get("category") == category),
        ("results", isinstance(got, dict) and got.get("results") == []),
    )
    return [f"{label}: {name}" for name, held in checks if not held]


async def probe_append_in_transaction_fault_server():
    failures = []
    for stage in ("SELECT", "INSERT"):
        got = await append_in_transaction("t", "a", "id-1", {}, {}, "1", _conn(stage))
        failures += _wrong(f"append_in_transaction failing {stage}", got, "append_failed", "server")
    return failures
