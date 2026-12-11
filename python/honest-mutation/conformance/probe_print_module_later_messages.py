# scenario: print_module attempts later messages after one is lost on the same stream
# inherits: hd=python/honest-mutation/honest-mutation.hd::print_module -> feature=specs/features/honest-mutation.feature::print_module attempts later messages after one is lost on the same stream
"""print_module attempts later messages after one is lost on the same stream."""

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
payload = json.load(sys.stdin)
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
if payload["function"] == "print_module":
    payload["args"][4] = {int(k): v for k, v in payload["args"][4].items()}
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
        done = subprocess.run([sys.executable, "-c", CHILD], input=json.dumps(payload), capture_output=True, text=True, env=env, cwd=tmp, timeout=60)
        if not result.exists():
            bad.append(f"{label}: child: no result, exit {done.returncode}: {done.stderr[-300:]}")
            return None
        return {**json.loads(result.read_text()), "fd1": done.stdout, "fd2": done.stderr}


def quiet(bad, label, seen, answer):
    check(bad, f"{label} raised", seen["raised"], None)
    check(bad, f"{label} answer", seen["answer"], answer)
    check(bad, f"{label} descriptors 1 and 2", (seen["fd1"], seen["fd2"]), ("", ""))


BASELINE = {"observation": "survived", "cause": None}
TALLY = {"total": 4, "caught": 1, "set_aside": 0, "undeclared": ["arith  a", "arith  b"],
         "undecided": [{"position": 2, "line": "const  c", "excused": False}, {"position": 3, "line": "const  d", "excused": True}],
         "unspliced": ["cmp  e"], "gate_status": 1}
INVENTORY = {"candidates": [], "jobs": [], "unparsed": []}
ARGS = ["fx", BASELINE, TALLY, INVENTORY, {"2": "why c", "3": "why d"}, "harness_fault"]
STDOUT = ["mutate: honest-fx \u2014 1 caught, 0 set aside, 2 undeclared, 2 undecided of 4 mutants\n",
          "  SURVIVED  arith  a\n",
          "  SURVIVED  arith  b\n",
          "  UNDECIDED const  c\n              why c; UNDECLARED \u2014 this is what fails the gate\n",
          "  UNDECIDED const  d\n              why d; declared\n"]
UNSPLICED = ["mutate: honest-fx \u2014 1 of 5 mutants could not be spliced into the source. "
             "mutate_source generated them but the harness could not place them, so the generated byte range "
             "and original source disagree \u2014 a harness fault, not a suite fault. The gate cannot measure "
             "what it cannot splice, so this is a hard failure.",
             "  UNSPLICED cmp  e"]


def probe_print_module_later_messages():
    bad = []
    seen = call(bad, "first fails", "honest_mutation.run", "print_module", ARGS, {"stdout": "first_write_fails", "stderr": "memory"})
    if seen is not None:
        check(bad, "raised", seen["raised"], None)
        check(bad, "later messages in order, first not retried", seen["stdout"], "".join(STDOUT[1:]))
    return bad
