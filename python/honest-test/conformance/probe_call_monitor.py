"""Exercise the concrete nondeterminism targets through their real public bindings."""

import asyncio
import builtins
import getpass
import multiprocessing
import os
import platform
import random
import secrets
import threading
import time
import uuid

from honest_test import NONDETERMINISTIC_CALLS, call_monitor
from honest_test.io_boundary import _available_call_target


def _cases():
    return {
        "time.time": (time, "time", ()),
        "time.time_ns": (time, "time_ns", ()),
        "time.monotonic": (time, "monotonic", ()),
        "time.perf_counter": (time, "perf_counter", ()),
        "time.process_time": (time, "process_time", ()),
        "time.sleep": (time, "sleep", (0,)),
        "random.random": (random, "random", ()),
        "random.randint": (random, "randint", (1, 1)),
        "random.getrandbits": (random, "getrandbits", (0,)),
        "random.choice": (random, "choice", (("only",),)),
        "random.randrange": (random, "randrange", (1,)),
        "secrets.choice": (secrets, "choice", (("only",),)),
        "secrets.randbelow": (secrets, "randbelow", (1,)),
        "secrets.randbits": (secrets, "randbits", (0,)),
        "secrets.token_bytes": (secrets, "token_bytes", (0,)),
        "secrets.token_hex": (secrets, "token_hex", (0,)),
        "secrets.token_urlsafe": (secrets, "token_urlsafe", (0,)),
        "uuid.uuid1": (uuid, "uuid1", (1, 1)),
        "uuid.uuid3": (uuid, "uuid3", (uuid.NAMESPACE_DNS, "x54.invalid")),
        "uuid.uuid4": (uuid, "uuid4", ()),
        "uuid.uuid5": (uuid, "uuid5", (uuid.NAMESPACE_DNS, "x54.invalid")),
        "os.urandom": (os, "urandom", (0,)),
        "os.getenv": (os, "getenv", ("HONEST_X54_PROBE", None)),
        "os.getlogin": (os, "getlogin", ()),
        "os.getpid": (os, "getpid", ()),
        "os.getppid": (os, "getppid", ()),
        "os.getcwd": (os, "getcwd", ()),
        "os.uname": (os, "uname", ()),
        "os.environ.get": (os.environ, "get", ("HONEST_X54_PROBE", None)),
        "getpass.getuser": (getpass, "getuser", ()),
        "platform.machine": (platform, "machine", ()),
        "platform.node": (platform, "node", ()),
        "platform.release": (platform, "release", ()),
        "platform.system": (platform, "system", ()),
        "platform.version": (platform, "version", ()),
        "platform.python_version": (platform, "python_version", ()),
        "threading.current_thread": (threading, "current_thread", ()),
        "threading.get_ident": (threading, "get_ident", ()),
        "threading.active_count": (threading, "active_count", ()),
        "multiprocessing.current_process": (multiprocessing, "current_process", ()),
        "multiprocessing.cpu_count": (multiprocessing, "cpu_count", ()),
        "asyncio.get_event_loop": (asyncio, "get_event_loop", ()),
        "asyncio.current_task": (asyncio, "current_task", ()),
        "id": (builtins, "id", (object(),)),
    }


def _result(call, args):
    try:
        return call(*args)
    except (OSError, NotImplementedError) as error:
        return type(error), error.args


async def _run_targets():
    failures = []
    availability = (
        _available_call_target(("os.getlogin", time, "getlogin")),
        _available_call_target(("os.uname", time, "uname")),
        _available_call_target(("time.sleep", time, "sleep")),
    )
    if availability != (False, False, True):
        failures.append(f"only absent optional OS bindings may be skipped: {availability!r}")
    cases = _cases()
    if tuple(cases) != NONDETERMINISTIC_CALLS:
        failures.append("the declared runtime inventory must exactly match its real-call witnesses")

    environment = os.environ
    environment_keys = tuple(vars(environment))
    clock_calls = {"time.time", "time.time_ns", "time.monotonic", "time.perf_counter", "time.process_time"}
    unstable = clock_calls | {"random.random", "uuid.uuid1", "uuid.uuid4"}
    for name, (owner, attr, args) in cases.items():
        if name in {"os.getlogin", "os.uname"} and not hasattr(owner, attr):
            continue
        original = getattr(owner, attr)
        expected_result = _result(original, args)
        observed = []

        def link(manifest):
            observed.append(_result(getattr(owner, attr), manifest))

        record = call_monitor(link, args)
        if not record or record[0] != name or record.count(name) != 1:
            failures.append(f"{name} did not record its own name once as the first call: {record!r}")
        if len(observed) != 1 or (name not in unstable and observed[0] != expected_result):
            failures.append(f"{name} changed the call result or number of invocations: {observed!r}")
        if getattr(owner, attr) != original:
            failures.append(f"{name} did not restore its original binding")

    if os.environ is not environment or tuple(vars(environment)) != environment_keys:
        failures.append("the nested environment wrapper changed object identity or its own attributes")

    clean = call_monitor(lambda _: (time.gmtime(0), os.fspath("inert"), len(())), {})
    if clean != []:
        failures.append(f"unlisted calls must be unaffected: {clean!r}")

    original_clock = time.time
    failure = RuntimeError("x54 link failure")

    def broken(_):
        time.time()
        raise failure

    try:
        call_monitor(broken, {})
    except RuntimeError as error:
        if error is not failure or time.time is not original_clock:
            failures.append("a failed link must propagate the same exception and restore the clock")
    else:
        failures.append("a failed link must propagate its exception")

    def nested(_):
        get = os.environ.get
        calls = call_monitor(lambda _: os.environ.get("HONEST_X54_PROBE"), {})
        if calls != ["os.environ.get"] or os.environ.get is not get:
            failures.append("an inner monitor must restore the outer environment wrapper")

    if call_monitor(nested, {}) != ["os.environ.get"]:
        failures.append("an inner monitor must delegate to the outer environment wrapper once")

    return failures


def probe_call_monitor():
    state = random.getstate()
    try:
        return asyncio.run(_run_targets())
    finally:
        random.setstate(state)


def run():
    messages = probe_call_monitor()
    for message in messages:
        print(f"FAIL probe_call_monitor: {message}")
    print(f"call_monitor: {'passed' if not messages else f'{len(messages)} failed'}")
    return int(bool(messages))


if __name__ == "__main__":
    raise SystemExit(run())
