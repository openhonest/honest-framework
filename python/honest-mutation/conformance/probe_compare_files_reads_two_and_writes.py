# scenario: compare_files reads the two reports and writes the comparison
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::compare_files -> feature=specs/features/honest-mutation.feature::compare_files reads the two reports and writes the comparison -> test=python/honest-mutation/conformance/probe_compare_files_reads_two_and_writes.py::probe_compare_files_reads_two_and_writes
"""compare_files reads the two reports and writes the comparison."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import honest_mutation.report as mutate_report
from honest_mutation.report import compare_files

def H(c):
    return c * 64

def SPAN(a, b):
    return {"start_byte": a, "end_byte": b}

def IDENT(unit="honest-check/src/honest_check/a.py", unit_sha256=H("a"), change_kind="compare", span=(10, 12), original_sha256=H("1"), replacement_sha256=H("2"), generator=None):
    return {"unit": unit, "unit_sha256": unit_sha256, "change_kind": change_kind, "span": None if span is None else SPAN(*span), "generator_evidence_sha256": generator, "original_sha256": original_sha256, "replacement_sha256": replacement_sha256}

def ENTRY(identity, observation="caught", cause=None, anchor=None, approval=None):
    return {"identity": identity, "anchor": None if anchor is None else {"definition_sha256": anchor[0], "span": SPAN(*anchor[1])}, "observation": observation, "cause": cause, "approval": approval, "shared_run": None}

def UNIT(path="honest-check/src/honest_check/a.py", sha256=H("a"), in_scope=True, definitions=()):
    return {"path": path, "sha256": sha256, "in_scope": in_scope, "definitions": None if definitions is None else [{"sha256": d, "span": SPAN(0, 40)} for d in definitions]}

def REPORT(entries, **over):
    base = {"format_major": 1, "format_minor": 0, "complete": True, "incomplete_cause": None, "baseline": "passed", "module": "check", "only": None,
            "files": [{"path": "honest-check/conformance/run_conformance.py", "kind": "suite", "sha256": H("c")}],
            "units": [UNIT()], "generator_sha256": H("d"), "runtime": {"implementation": "cpython", "version": "3.13.0"}, "dependency_sha256": H("e"),
            "bounds": {"timeout_seconds": 30, "deadline_seconds": 45, "memory_bytes": 536870912}, "unverified_artifacts": [], "units_without_inventory": [], "entries": entries, "unmatched_approvals": [], "gate_verdict": "passed"}
    return {**base, **over}

def DOC(report):
    rest = {k: v for k, v in report.items() if k not in ("format_major", "format_minor")}
    return (json.dumps({**rest, "format": {"major": report["format_major"], "minor": report["format_minor"]}}, sort_keys=True, separators=(",", ":")) + "\n").encode()

def DEC(report):
    return {"report": report, "sha256": None if report is None else hashlib.sha256(DOC(report)).hexdigest()}

def CHECK(bad, name, got, expect):
    if got != expect:
        bad.append(f"{name}: got {got!r}, expected {expect!r}")

def VERDICTS(comparison):
    return sorted(((v["identity"]["change_kind"], v["result"], v["rule"]) for v in comparison["not_held"]), key=repr)

# The real streams need a child process. A plain import there would load the source on disk,
# so the child is handed the source this process loaded, as in honest-test's probe_io_monitor.
HANDOFF = """
import sys, types
_loaded = types.ModuleType("honest_mutation.report")
_loaded.__file__ = sys.argv.pop(2)
sys.modules[_loaded.__name__] = _loaded
exec(compile(sys.argv.pop(1), _loaded.__file__, "exec"), _loaded.__dict__)
"""


def loaded_source():
    spec = mutate_report.__spec__
    return [spec.loader.get_source(spec.name), mutate_report.__file__]


def CHILD(code, *args, stdin_pipe_closed=False):
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(p for p in sys.path if p), "PYTHONDONTWRITEBYTECODE": "1"}
    if stdin_pipe_closed:
        read_end, write_end = os.pipe()
        os.close(read_end)
        done = subprocess.run([sys.executable, "-c", HANDOFF + code, *loaded_source(), *args], env=env, stdout=write_end, stderr=subprocess.PIPE, timeout=60)
        os.close(write_end)
        return done.returncode, b"", done.stderr
    done = subprocess.run([sys.executable, "-c", HANDOFF + code, *loaded_source(), *args], env=env, capture_output=True, timeout=60)
    return done.returncode, done.stdout, done.stderr

MAIN = "import sys\nfrom honest_mutation.report import main\nsys.exit(main(sys.argv[1:]))"

AUDITED = """
import sys
from honest_mutation.report import compare_files
opened = []
def hook(event, args):
    if event == "open" and isinstance(args[0], str) and not args[0].endswith((".py", ".pyc")) and not args[0].startswith(sys.base_prefix):
        opened.append(args[0])
sys.addaudithook(hook)
status = compare_files(sys.argv[1:])
sys.stdout.flush()
sys.stderr.write("\\nAUDIT" + repr([status, sorted(opened)]))
"""


def probe_compare_files_reads_two_and_writes():
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        a, b = Path(tmp, "a.json"), Path(tmp, "b.json")
        a.write_bytes(DOC(REPORT([ENTRY(IDENT())])))
        b.write_bytes(DOC(REPORT([ENTRY(IDENT())])))
        code, out, err = CHILD(AUDITED, "compare", str(a), str(b))
        seen = err.decode().rsplit("AUDIT", 1)[-1]
        CHECK(bad, "status and files opened", seen, repr([0, sorted([str(a), str(b)])]))
        CHECK(bad, "stdout", out, b'{"answer":"held","differences":[],"not_held":[]}\n')
    return bad
