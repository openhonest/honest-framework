# scenario: read_worker treats a message with an unknown ending as a failed channel
# inherits: hd=python/honest-mutation/honest-mutation.hd::read_worker -> feature=specs/features/honest-mutation.feature::read_worker treats a message with an unknown ending as a failed channel
"""read_worker treats a message with an unknown ending as a failed channel."""

import multiprocessing
import time

from _support import canonical
from honest_mutation.run import read_worker


def seen_for(ending):
    receive, send = multiprocessing.Pipe(False)
    process = multiprocessing.get_context("spawn").Process(target=time.sleep, args=(30,))
    process.start()
    try:
        send.send({"ending": ending, "errno": None, "reason": "anything", "law": None})
        sight = read_worker({"process": process, "results": receive}, 0)
    finally:
        process.kill()
        process.join()
    return {key: sight[key] for key in ("worker", "alive", "has_result", "channel_failed", "message")}


def probe_read_worker_unknown_ending():
    bad = canonical()
    got = seen_for("finished")
    expect = {"worker": 0, "alive": True, "has_result": True, "channel_failed": True, "message": None}
    bad += [] if got == expect else [f"unknown ending: got {got!r}, expected {expect!r}"]
    known = seen_for("returned")
    accepted = {**expect, "channel_failed": False, "message": {"ending": "returned", "errno": None, "reason": "anything", "law": None}}
    return bad + ([] if known == accepted else [f"known ending: got {known!r}, expected {accepted!r}"])
