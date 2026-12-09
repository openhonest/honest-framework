# scenario: finish_report keeps the publication status when its notice is lost
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::finish_report -> feature=specs/features/honest-mutation.feature::finish_report keeps the publication status when its notice is lost -> test=python/honest-mutation/conformance/probe_finish_report_notice_lost.py::probe_finish_report_notice_lost
"""finish_report keeps the publication status when its notice is lost."""

import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import tempfile


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


CHILD = r"""
import io, json, os, sys, types
payload = json.loads(sys.argv[1])
for name, source, file in payload["sources"]:
    module = types.ModuleType(name)
    module.__file__ = file
    sys.modules[name] = module
    exec(compile(source, file, "exec"), module.__dict__)
unit = getattr(sys.modules[payload["module"]], payload["function"])
pipes, memory, writes = {}, {}, {}


def broken(pending):
    reading, writing = os.pipe()
    os.close(reading)
    stream = open(writing, "w", encoding="utf-8")
    if pending:
        stream.write("pending")  # buffered, so the next flush of the object raises
    return stream


def piped(name, encoding, errors, earlier):
    reading, writing = os.pipe()
    pipes[name] = (reading, open(writing, "w", encoding=encoding, errors=errors))
    pipes[name][1].write(earlier)
    return pipes[name][1]


def failing(name, error, times):
    # An in-memory stream: its fileno is unsupported. Its first `times` writes raise.
    stream, real = io.StringIO(), None
    real, writes[name] = stream.write, []

    def write(text):
        writes[name].append(text)
        if len(writes[name]) <= times:
            raise {"OSError": OSError, "RuntimeError": RuntimeError}[error]("refused")
        return real(text)

    stream.write = write
    memory[name] = stream
    return stream


def build(name, kind):
    if kind == "none":
        return None
    if kind == "closed":
        stream = io.StringIO()
        stream.close()
        return stream
    if kind == "closed_file":
        stream = open(os.devnull, "w")
        stream.close()
        return stream
    if kind == "broken":
        return broken(False)
    if kind == "flush_fails":
        return broken(True)
    if kind == "write_fails":
        return failing(name, "OSError", 10**6)
    if kind == "first_write_fails":
        return failing(name, "OSError", 1)
    if kind == "runtime_error":
        return failing(name, "RuntimeError", 10**6)
    if kind == "memory":
        memory[name] = io.StringIO()
        return memory[name]
    if kind == "pipe":
        return piped(name, "utf-8", "strict", "")
    if kind == "ascii_strict":
        return piped(name, "ascii", "strict", "")
    if kind == "ascii_replace":
        return piped(name, "ascii", "replace", "earlier ")
    raise LookupError(kind)


for name, kind in payload["streams"].items():
    setattr(sys, name, build(name, kind))
out = {"raised": None, "answer": None}
try:
    out["answer"] = unit(*payload["args"])
except BaseException as error:
    out["raised"] = type(error).__name__
for name, (reading, stream) in pipes.items():
    arrived_before_close = None
    stream.close()
    with open(reading, "rb") as handle:
        out[name] = handle.read().decode("utf-8")
for name, stream in memory.items():
    out[name] = stream.getvalue()
out["writes"] = {name: len(seen) for name, seen in writes.items()}
with open(payload["result"], "w") as handle:
    json.dump(out, handle)
for stream in (sys.__stdout__, sys.__stderr__):
    stream.flush()
os._exit(0)
"""


def call(bad, label, module, function, args, streams):
    """Answer what the child saw, with what reached its real descriptors 1 and 2."""
    sources = []
    for name in dict.fromkeys(["honest_mutation.capture", "honest_mutation.report", module]):
        spec = importlib.util.find_spec(name)
        sources.append([name, spec.loader.get_source(name), spec.origin])
    with tempfile.TemporaryDirectory() as tmp:
        result = pathlib.Path(tmp, "result.json")
        payload = {"sources": sources, "module": module, "function": function, "args": args, "streams": streams, "result": str(result)}
        env = {**os.environ, "PYTHONPATH": os.pathsep.join(p for p in sys.path if p), "PYTHONDONTWRITEBYTECODE": "1"}
        env.pop("PYTHONUNBUFFERED", None)
        done = subprocess.run([sys.executable, "-c", CHILD, json.dumps(payload)], capture_output=True, text=True, env=env, cwd=tmp, timeout=60)
        if not result.exists():
            bad.append(f"{label}: child: no result, exit {done.returncode}: {done.stderr[-300:]}")
            return None
        return {**json.loads(result.read_text()), "fd1": done.stdout, "fd2": done.stderr}


def quiet(bad, label, seen, answer):
    check(bad, f"{label} raised", seen["raised"], None)
    check(bad, f"{label} answer", seen["answer"], answer)
    check(bad, f"{label} descriptors 1 and 2", (seen["fd1"], seen["fd2"]), ("", ""))


def sessions(root):
    """A requested session whose report cannot be written, then one with a session fault."""
    for path, data in (("honest-check/src/honest_check/rules.py", "x = 1\n"), ("honest-check/conformance/probe_a.py", "assert True\n"),
                       ("honest-check/pyproject.toml", "[project]\n"), ("pyproject.toml", "[tool.uv.workspace]\n"), ("uv.lock", "version = 1\n")):
        target = pathlib.Path(root, path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(data)
    request = {"requested": True, "path": str(pathlib.Path(root, "absent", "out.json")), "selectors": ["check"], "fault": None}
    frozen = {"module": "check", "only": None, "files": [], "units": [], "generator_sha256": "a" * 64,
              "runtime": {"implementation": "cpython", "version": "3.13.0"}, "dependency_sha256": "b" * 64,
              "approvals": {}, "unverified_artifacts": []}
    bounds = {"timeout_seconds": 10, "deadline_seconds": 20, "memory_bytes": 1000}
    base = {"request": request, "root": root, "bounds": bounds}
    yield "unwritable", {**base, "frozen": frozen, "fault": None}
    yield "session fault", {**base, "frozen": None, "fault": {"problem": "input_unreadable", "remedy": "r"}}


def probe_finish_report_notice_lost():
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        for name, session in sessions(tmp):
            for status in (0, 1):
                capture = {"baseline": "passed", "changes": [], "gate_status": status, "stopped": None, "unparsed": []}
                for kind in ("broken", "flush_fails", "none", "closed"):
                    label = f"{name} gate {status} stderr {kind}"
                    seen = call(bad, label, "honest_mutation.report", "finish_report", [session, capture], {"stderr": kind})
                    if seen is not None:
                        quiet(bad, label, seen, 3)
        check(bad, "no report appeared", pathlib.Path(tmp, "absent").exists(), False)
    return bad
