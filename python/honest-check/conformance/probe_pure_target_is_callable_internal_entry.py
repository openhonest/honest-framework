# scenario: pure_target_is_callable rejects a cross-distribution target published only by an internal entry
# inherits: hd=python/honest-check/honest-check.hd::pure_target_is_callable -> feature=specs/features/honest-check.feature::pure_target_is_callable rejects a cross-distribution target published only by an internal entry -> test=python/honest-check/conformance/probe_pure_target_is_callable_internal_entry.py::probe_pure_target_is_callable_internal_entry
"""HC-REF012 regression (Adam PR #8 finding, 2026-12-03).

An INTERNAL entry does NOT publish a function across a distribution boundary.
`entry "internal honest-observe" -> is_fault` is a note about who inside the
distribution reaches is_fault; it is not an export surface. So when
honest-observe (one distribution) reaches honest-type.is_fault (another
distribution) and the ONLY entry naming is_fault is that internal one -- with no
non-internal entry, no exports entry, no __all__ export -- the cross-distribution
target is NOT published and pure_target_is_callable must return False.

The buggy `_published_strict` (commit 4d9bb7e) collects every entry target,
internal ones included, and so wrongly reports is_fault published across the
boundary -> wrongly True.

The second case re-pins the honest carve-out: a same-distribution sibling pure
fn with NO entry and NO export is callable -- the pure_call is the coupling.

Every Declaration is parsed from real .hd text through honest_design.read_hd;
`paths` and `dist_roots` are plain data. No mocks.
"""

from honest_design import read_hd


def _module(source):
    """Parse one .hd module from real source text."""
    return read_hd(source)["ok"]["modules"][0]


# honest-type declares `is_fault` as a plain pure fn with NO side effect, and its
# ONLY entry is an INTERNAL entry (callsite begins with "internal "). No
# non-internal entry, no exports entry, no __all__: NOT published across a
# distribution boundary.
_HONEST_TYPE_INTERNAL_ONLY = _module(
    "module honest-type\n"
    '  fn is_fault : () -> bool note "returns true when the value is a fault"\n'
    '  entry "internal honest-observe" -> is_fault\n'
)

# A same-distribution sibling: `helper`, a plain pure fn with NO side effect,
# exposed through NO entry and NO export.
_UTILS_UNPUBLISHED = _module(
    "module utils\n"
    '  fn helper : () -> int note "an interior plain pure fn, unpublished"\n'
)

# The caller module. Its name is the `caller` arg; its .hd path is placed in
# `paths` per case to make it a cross-distribution peer or a sibling.
_CALLER = _module(
    "module caller\n"
    '  fn use : () -> int note "the calling module, writes the pure_call"\n'
)


# Directory layout, as plain data.
_SHARED_DIR = "/repo/dist_a"
_CALLER_OTHER_DIR = "/repo/dist_caller"
_TARGET_OTHER_DIR = "/repo/dist_target"


def _case(label, target, declarations, caller, paths, dist_roots, expect):
    return {
        "label": label,
        "given": {
            "target": target,
            "declarations": declarations,
            "caller": caller,
            "paths": paths,
            "dist_roots": dist_roots,
        },
        "expect": expect,
    }


_CASES = [
    # 1. REJECT the crossing: honest-observe -> honest-type.is_fault, different
    # parent directories (cross-distribution), and the ONLY entry naming is_fault
    # is an INTERNAL entry. Strict publication applies, an internal entry does not
    # publish across the boundary, so the target is NOT callable.
    _case(
        label="cross-distribution internal-only entry -> False",
        target="honest-type.is_fault",
        declarations={
            "honest-observe": _CALLER,
            "honest-type": _HONEST_TYPE_INTERNAL_ONLY,
        },
        caller="honest-observe",
        paths={
            "honest-observe": f"{_CALLER_OTHER_DIR}/honest-observe.hd",
            "honest-type": f"{_TARGET_OTHER_DIR}/honest-type.hd",
        },
        dist_roots={_CALLER_OTHER_DIR, _TARGET_OTHER_DIR},
        expect=False,
    ),
    # 2. ADMIT the sibling: a same-distribution sibling pure fn with NO entry and
    # NO export, caller and target .hd sharing ONE parent directory that IS in
    # dist_roots. The pure_call is itself the coupling -> callable. The non-trivial
    # literal TRUE a return-False stub cannot fake.
    _case(
        label="same-distribution sibling unpublished -> True",
        target="utils.helper",
        declarations={"caller": _CALLER, "utils": _UTILS_UNPUBLISHED},
        caller="caller",
        paths={
            "caller": f"{_SHARED_DIR}/caller.hd",
            "utils": f"{_SHARED_DIR}/utils.hd",
        },
        dist_roots={_SHARED_DIR},
        expect=True,
    ),
]


def probe_pure_target_is_callable_internal_entry():
    """A cross-distribution target published ONLY by an internal entry is not
    callable; a same-distribution sibling unpublished pure fn is."""
    try:
        from honest_check.seams import pure_target_is_callable
    except ImportError as exc:
        return [f"cannot import pure_target_is_callable: {exc}"]

    bad = []
    for case in _CASES:
        given = case["given"]
        got = pure_target_is_callable(
            given["target"],
            given["declarations"],
            given["caller"],
            given["paths"],
            given["dist_roots"],
        )
        if got != case["expect"]:
            bad.append(
                f"[{case['label']}] "
                f"pure_target_is_callable({given['target']!r}, declarations, "
                f"{given['caller']!r}, paths, dist_roots={given['dist_roots']!r}) "
                f"-> {got!r}, expected {case['expect']!r}"
            )
    return bad
