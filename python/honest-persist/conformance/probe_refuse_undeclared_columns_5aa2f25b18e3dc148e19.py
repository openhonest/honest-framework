# scenario: refuse_undeclared_columns refuses a column no model declares
# inherits: hd=python/honest-persist/honest-persist.hd::refuse_undeclared_columns -> feature=specs/features/honest-persist.feature::refuse_undeclared_columns refuses a column no model declares
import asyncio
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory

from honest_persist import query_ask
from honest_persist import is_fault, lifecycle_turn, query_deposit, session_open


_MODEL = {
    "name": "Widget", "table": "widgets",
    "columns": [
        {"name": "id", "declared_type": "integer", "renamed_from": None, "references": None},
        {"name": "name", "declared_type": "text", "renamed_from": None, "references": None},
    ],
    "dropping": [], "indexes": [], "constraints": [],
}
_WRITES = (
    ('Widget.where(id=1).rows({"legacy": "changed"}).change', "UPDATE assignment"),
    ('Widget.rows({"id": 2, "name": "b"}, {"id": 3, "name": "c", "legacy": "late"}).add',
     "later INSERT row"),
    ('Widget.rows({"id": 4, "name": "d", "legacy": "unexpected"}).add', "INSERT assignment"),
)


async def _exercise(path):
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE widgets (id INTEGER PRIMARY KEY, name TEXT, legacy TEXT)")
        connection.execute("INSERT INTO widgets VALUES (1, 'a', 'original')")
    db = await session_open(str(path), "exit_immediately", None, None)
    for drainer in db["crew"]["drainers"]:
        drainer.cancel()
    await asyncio.gather(*db["crew"]["drainers"], return_exceptions=True)
    connections = [*db["connections"], *db["writers"]]
    traces = []
    for connection in connections:
        connection.set_trace_callback(traces.append)

    def refused(result):
        return (
            is_fault(result) and result.get("code") == "undeclared_column"
            and result.get("category") == "refused"
            and result.get("detail") == {"model": "Widget", "unknown": ["legacy"], "declares": ["id", "name"]}
            and "legacy" in result.get("message", "")
        )

    failures = []
    try:
        for written, label in _WRITES:
            incoming = asyncio.create_task(query_ask(db, _MODEL, written))
            await asyncio.sleep(0)
            deposited = bool(db["crew"]["writes"])
            if deposited:
                await lifecycle_turn({"db": db, "writer": db["writers"][0]})
            try:
                result = await asyncio.wait_for(incoming, 1)
            except TimeoutError:
                result = None
            if not refused(result) or deposited or traces:
                failures.append(f"query_ask must refuse {label} before deposit or driver I/O")
            traces.clear()
            result = query_deposit(db, _MODEL, written)
            if not refused(result) or db["crew"]["writes"] or traces:
                failures.append(f"query_deposit must refuse {label} before deposit or driver I/O")
            if db["crew"]["writes"]:
                await lifecycle_turn({"db": db, "writer": db["writers"][0]})
            traces.clear()
    finally:
        for connection in connections:
            connection.close()
    with sqlite3.connect(path) as connection:
        if connection.execute("SELECT * FROM widgets ORDER BY id").fetchall() != [(1, "a", "original")]:
            failures.append("refused writes must preserve the original SQLite rows")
    return failures


def probe_inbound_undeclared_assignment():
    with TemporaryDirectory() as temp:
        return asyncio.run(_exercise(Path(temp) / "columns.sqlite"))
