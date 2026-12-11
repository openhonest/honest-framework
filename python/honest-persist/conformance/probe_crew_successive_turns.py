"""Inert §8.6 controls for the lifetime of a drainer over successive turns."""

import asyncio
from contextlib import closing
import sqlite3
from unittest import TestCase

from honest_persist.crew import crew_deposit, crew_make, crew_start, crew_stop, crew_wait_for_work
from honest_persist.doors import lifecycle_turn, query_collect
from honest_persist.types import is_fault, no_match


async def probe_crew_successive_turns():
    crew = crew_make()
    idle = asyncio.Event()
    with closing(sqlite3.connect(":memory:")) as connection:
        connection.execute("CREATE TABLE items (value TEXT NOT NULL)")
        db = {"target": ":memory:", "engine": "sqlite", "crew": crew, "channel": None,
              "connections": [connection], "writers": [connection]}

        async def turn(draining):
            result = await lifecycle_turn(draining)
            idle.set()
            return result

        await crew_start(db, turn)
        tasks = list(crew["drainers"])
        try:
            await asyncio.wait_for(idle.wait(), 1)
            bad = crew_deposit(crew, {"text": "INSERT INTO items VALUES (NULL)", "parameters": {}})
            refused = await asyncio.wait_for(query_collect(db, bad), 1)
            assert is_fault(refused) and refused["code"] == "write_refused", refused
            good = crew_deposit(crew, {"text": "INSERT INTO items VALUES ('later')", "parameters": {}})
            assert await asyncio.wait_for(query_collect(db, good), 1) == 1
            assert connection.execute("SELECT value FROM items").fetchall() == [("later",)]
            assert crew["drainers"] == tasks and not tasks[0].done()
        finally:
            assert await asyncio.wait_for(crew_stop(crew), 1) is None
        assert all(task.done() for task in tasks)
        assert crew["arrivals"] == [] and crew["waiting"] == {} and crew["writes"] == {}


async def probe_crew_stops_on_no_match():
    crew = crew_make()
    parked_writer = object()
    db = {"crew": crew, "writers": [parked_writer]}
    miss = no_match("engines", ["absent"], ["sqlite"], "no_row_for_the_key", "absent")
    turns = []

    async def turn(draining):
        turns.append(draining["writer"])
        await asyncio.sleep(0)
        return miss

    await crew_start(db, turn)
    try:
        with TestCase().assertLogs("honest_persist", level="ERROR") as logged:
            observed = await asyncio.wait_for(crew["drainers"][0], 1)
        assert observed == miss and turns == [parked_writer]
        assert len(logged.records) == 1 and "drainer_driver_missing" in logged.output[0]
        assert "absent" in logged.output[0]
    finally:
        assert await asyncio.wait_for(crew_stop(crew), 1) is None


async def probe_crew_stops_before_first_turn():
    crew = crew_make()
    db = {"crew": crew, "writers": [object()]}
    turns = []

    async def turn(draining):
        turns.append(draining)
        await crew_wait_for_work(draining)

    await crew_start(db, turn)
    assert await crew_stop(crew) is None
    assert turns == []


if __name__ == "__main__":
    asyncio.run(probe_crew_successive_turns())
    asyncio.run(probe_crew_stops_on_no_match())
    asyncio.run(asyncio.wait_for(probe_crew_stops_before_first_turn(), 1))
    print("PASS: successive turns, missing driver and stop before first turn")
