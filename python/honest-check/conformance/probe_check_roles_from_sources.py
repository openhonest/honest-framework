# scenario: check_roles_from_sources reaches a recovered function through a cross-file dispatch table
# inherits: hd=python/honest-check/honest-check.hd::check_roles_from_sources -> feature=specs/features/honest-check.feature::check_roles_from_sources reaches a recovered function through a cross-file dispatch table
"""Check raw role analysis across a recognized Python entry and a recovered Python file."""

from itertools import compress

from honest_check import crossing, pair_source
from honest_check.diagnostics import NOTHING
from honest_design import read_hd


def probe_check_roles_from_sources() -> list[str]:
    """Check the complete orphan diagnostic and the explicit no-declaration result."""
    check = vars(crossing).get("check_roles_from_sources")
    match check:
        case None:
            return ["cannot import name 'check_roles_from_sources' from 'honest_check.crossing'"]

    sources = [
        pair_source(path="pkg/entry.py", text=b"def run(kind): return handlers[kind]\n"),
        pair_source(
            path="pkg/work.py",
            text=(
                b"# caf\xc3\xa9\n"
                b"def picked(): pass\n"
                b"def stranded(): pass\n"
                b'handlers = {"only": picked, "literal": 1}\n'
                b'unused = {"x": stranded}\n'
                b"broken =\n"
            ),
        ),
    ]
    parsed = read_hd("module demo\n  layer correctness\n  fn run : (kind: str) -> int\n")
    declaration, = parsed["ok"]["modules"]
    orphan = {
        "rule_id": "HC-R001",
        "severity": "error",
        "source_location": "pkg/work.py:3:1",
        "message": "orphan function: no role, not reachable",
        "context": "def stranded(): pass",
        "fixable": False,
    }

    failures = []
    for label, roles, expected in (
        ("with declaration", declaration, [orphan]),
        ("with NOTHING", NOTHING, []),
    ):
        observed = check(sources=sources, declaration=roles)
        failures.extend(compress(
            [f"{label}: expected {expected!r}, got {observed!r}"],
            [observed != expected],
        ))
    return failures
