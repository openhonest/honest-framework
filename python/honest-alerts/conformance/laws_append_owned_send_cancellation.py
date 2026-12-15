# scenario: append_owned_send rolls back its transaction when the append is cancelled
# inherits: hd=python/honest-alerts/honest-alerts.hd::append_owned_send -> feature=specs/features/honest-alerts.feature::append_owned_send rolls back its transaction when the append is cancelled
"""Drive cancellation on an inert, explicitly suspended append while SQLite owns the transaction."""

import asyncio

from honest_alerts import boundary
from laws_run_send import _GIVEN
from tx_harness import ALL_MODES, committed, connect, database, watch


async def probe_append_owned_send_cancellation():
    failures = []
    for mode, settings in ALL_MODES:
        for refuse in (False, True):
            uri, keeper = database("none")
            conn = connect(uri, settings)
            entered = asyncio.Event()
            seen = watch(conn, ("ROLLBACK",) if refuse else ())
            append = boundary.append_in_transaction

            async def inert_append(*args):
                if args[-1] is not conn or not conn.in_transaction:
                    failures.append(f"{mode}: append must receive the owned connection")
                entered.set()
                await asyncio.Future()

            try:
                boundary.append_in_transaction = inert_append
                task = asyncio.create_task(boundary.run_send(**_GIVEN, conn=conn))
                await asyncio.wait_for(entered.wait(), 2)
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError as failure:
                    notes = getattr(failure, "__notes__", [])
                    if refuse and not any("not authorized" in note for note in notes):
                        failures.append(f"{mode}: refused rollback must be visible on the cancellation")
                    if not refuse and notes:
                        failures.append(f"{mode}: successful rollback should not annotate cancellation")
                else:
                    failures.append(f"{mode}: cancellation was swallowed")
                if conn.in_transaction != refuse or seen.count("ROLLBACK") != 1 or "COMMIT" in seen:
                    failures.append(f"{mode}, refusal={refuse}: transaction state {conn.in_transaction}, operations {seen!r}")
                if conn.in_transaction:
                    conn.set_authorizer(None)
                    conn.execute("ROLLBACK")
                if committed(keeper) != (0, 0):
                    failures.append(f"{mode}: some deliveries or events were committed")
            finally:
                boundary.append_in_transaction = append
                conn.close()
                keeper.close()
    return failures
