# scenario: print_module prints only the host's line for a baseline that did not survive
# inherits: hd=python/honest-mutation/honest-mutation.hd::print_module -> feature=specs/features/honest-mutation.feature::print_module prints only the host's line for a baseline that did not survive
"""print_module prints only the host's line for a baseline that did not survive."""

import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import tempfile

CHILD = r"""
import json, sys, types
payload = json.load(sys.stdin)
for name, source, file in payload["sources"]:
    module = types.ModuleType(name)
    module.__file__ = file
    sys.modules[name] = module
    exec(compile(source, file, "exec"), module.__dict__)
args = payload["args"]
args[4] = {int(k): v for k, v in args[4].items()}
answer = sys.modules["honest_mutation.run"].print_module(*args)
sys.exit(0 if answer is None else 7)
"""


def run(args, shared):
    """One real child. With shared, descriptors 1 and 2 are one pipe, so its bytes keep the write order."""
    sources = []
    for name in ("honest_mutation.capture", "honest_mutation.report", "honest_mutation.run"):
        spec = importlib.util.find_spec(name)
        sources.append([name, spec.loader.get_source(name), spec.origin])
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(p for p in sys.path if p), "PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8"}
    env.pop("PYTHONUNBUFFERED", None)
    with tempfile.TemporaryDirectory() as tmp:
        return subprocess.run([sys.executable, "-c", CHILD], input=json.dumps({"sources": sources, "args": args}),
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT if shared else subprocess.PIPE,
                              encoding="utf-8", env=env, cwd=tmp, timeout=60)


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def record(bad, label, args, expect):
    """Hold one call to its ordered record of (stream, message): order from the shared run, stream names from the split run."""
    merged, split = run(args, True), run(args, False)
    check(bad, f"{label} exits", (merged.returncode, split.returncode), (0, 0))
    check(bad, f"{label} shared record", merged.stdout, "".join(m + "\n" for _, m in expect))
    check(bad, f"{label} stdout", split.stdout, "".join(m + "\n" for s, m in expect if s == "stdout"))
    check(bad, f"{label} stderr", split.stderr, "".join(m + "\n" for s, m in expect if s == "stderr"))


NAME = "mutate: honest-fx \u2014"
TALLY = {"total": 3, "caught": 2, "set_aside": 0, "undeclared": ["arith  a"], "undecided": [], "unspliced": ["cmp  e"], "gate_status": 1}
INVENTORY = {"candidates": [], "jobs": [], "unparsed": ["src/honest_fx/b.py", "src/honest_fx/a.py"]}
UNPARSED = [("stderr", f"{NAME} src/honest_fx/b.py did not parse, no mutants"),
            ("stderr", f"{NAME} src/honest_fx/a.py did not parse, no mutants")]
CASES = [
    ("undecided", ("stderr", f"{NAME} the unmutated source is UNDECIDED (why base). Every mutant would be judged by the clock rather than by the suite, "
             "so no verdict in this run would mean anything. Raise the bound, or make the suite finish inside it.")),
    ("caught", ("stderr", f"{NAME} the conformance suite does not pass on the unmutated source; adequacy is undefined until it is green (fix the suite first).")),
]


def probe_print_module_unparsed_failed_baseline():
    bad = []
    for observation, line in CASES:
        args = ["fx", {"observation": observation, "cause": None}, TALLY, INVENTORY, {"-1": "why base"}, None]
        record(bad, observation, args, UNPARSED + [line])
    return bad
