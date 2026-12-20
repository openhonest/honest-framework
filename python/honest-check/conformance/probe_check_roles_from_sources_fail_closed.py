# scenario: check_roles_from_sources fails closed on an unplaceable path
# inherits: hd=python/honest-check/honest-check.hd::check_roles_from_sources -> feature=specs/features/honest-check.feature::check_roles_from_sources fails closed on an unplaceable path
"""Fail closed on an unplaceable path.

check_roles_from_sources asks grammar_for_path for each source's grammar. When
the path carries no grammar the table recognizes -- an unknown suffix or no
suffix at all -- grammar_for_path hands back a grammar err, and the err arm must
route that err value straight through advance_parse (ready == [], so the err's
value is returned) WITHOUT handing the raw bytes to the parser. A recognized
.py path takes the other arm: it is parsed and reaches check_parsed_roles, whose
whole-program orphan diagnostics come back as an ordinary list.

The err arm is a two-line guard:

    case {"err": _}:
        parsed = grammar

Break the key ("err" -> "") and the err dict stops matching, so it falls to
read_parsed_tree, which hands the err dict to the parser as if it were a grammar.
Delete the assignment (parsed = grammar -> pass) and parsed is never bound on the
err path. Either way the function stops returning the routed err value for an
unplaceable path -- it raises instead of failing closed -- and these cases turn
red.

The fault is asserted by is_err, code, category and detail.path only -- never by
the suffix-table message text, which embeds honest-parse's extension table
verbatim and is not this scenario's contract.
"""

from honest_check import crossing, pair_source
from honest_check.diagnostics import NOTHING
from honest_design import read_hd

_FAULT_CODE = "unplaceable_extension"
_FAULT_CATEGORY = "client"


def _roles_declaration():
    """A one-function declaration so the positive control reaches check_parsed_roles
    with a non-empty roled set."""
    parsed = read_hd("module demo\n  layer correctness\n  fn run : (kind: str) -> int\n")
    declaration, = parsed["ok"]["modules"]
    return declaration


def _dig(value, *keys):
    for key in keys:
        if not isinstance(value, dict):
            return None
        value = value.get(key)
    return value


# A recognized .py pair: an orphan function 'stranded' that no role and no
# dispatch reaches, so check_parsed_roles emits exactly one HC-R001.
_RECOGNIZED_SOURCES = [
    pair_source(path="pkg/entry.py", text=b"def run(kind): return handlers[kind]\n"),
    pair_source(
        path="pkg/work.py",
        text=(
            b"def picked(): pass\n"
            b"def stranded(): pass\n"
            b'handlers = {"only": picked}\n'
        ),
    ),
]

_RECOGNIZED_ORPHANS = [
    {
        "rule_id": "HC-R001",
        "severity": "error",
        "message": "orphan function: no role, not reachable",
        "source_location": "pkg/work.py:2:1",
        "context": "def stranded(): pass",
        "fixable": False,
    }
]


def _fault_failures(label, path, got):
    """Assert the routed ParseFailure by code, category and detail.path only --
    never by the suffix-table message text."""
    observed = {
        "is_err": _dig(got, "err", "is_err"),
        "category": _dig(got, "err", "category"),
        "code": _dig(got, "err", "code"),
        "detail.path": _dig(got, "err", "detail", "path"),
    }
    expected = {
        "is_err": True,
        "category": _FAULT_CATEGORY,
        "code": _FAULT_CODE,
        "detail.path": path,
    }
    return [
        f"{label}: err {field}: got {observed[field]!r}, "
        f"expected {expected[field]!r} (got {got!r})"
        for field in expected
        if observed[field] != expected[field]
    ]


def _diagnostics_failures(label, expect, got):
    if got != expect:
        return [f"{label}: got {got!r}, expected {expect!r}"]
    return []


def probe_check_roles_from_sources_fail_closed() -> list[str]:
    """An unplaceable (unknown-suffix or extensionless) path routes grammar_for_path's
    err value through by identity -- is_err true, code unplaceable_extension, category
    client, detail.path the supplied path -- and is never parsed as Python; a recognized
    .py path is parsed and reaches check_parsed_roles, yielding the ordinary diagnostics
    list."""
    check = vars(crossing).get("check_roles_from_sources")
    if check is None:
        return ["cannot import name 'check_roles_from_sources' from 'honest_check.crossing'"]

    cases = [
        {
            "label": "unknown-suffix path fails closed",
            "kind": "fault",
            "sources": [pair_source(path="svc/thing.unknown", text=b"def run(): pass\n")],
            "declaration": NOTHING,
            "path": "svc/thing.unknown",
        },
        {
            "label": "extensionless path fails closed",
            "kind": "fault",
            "sources": [pair_source(path="svc/thing", text=b"def run(): pass\n")],
            "declaration": NOTHING,
            "path": "svc/thing",
        },
        {
            "label": "recognized .py path reaches check_parsed_roles",
            "kind": "diagnostics",
            "sources": _RECOGNIZED_SOURCES,
            "declaration": _roles_declaration(),
            "expect": _RECOGNIZED_ORPHANS,
        },
    ]

    bad = []
    for case in cases:
        try:
            got = check(sources=case["sources"], declaration=case["declaration"])
        except Exception as exc:  # the fail-closed arm must route, never parse the err
            bad.append(
                f'{case["label"]}: raised {type(exc).__name__}: {exc}'
            )
            continue
        if case["kind"] == "fault":
            bad.extend(_fault_failures(case["label"], case["path"], got))
        else:
            bad.extend(_diagnostics_failures(case["label"], case["expect"], got))
    return bad
