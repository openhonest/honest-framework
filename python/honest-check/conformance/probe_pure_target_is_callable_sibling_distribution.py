# scenario: pure_target_is_callable
# inherits: hd=python/honest-check/honest-check.hd::pure_target_is_callable -> feature=specs/features/honest-check.feature::pure_target_is_callable returns true for a same-distribution sibling unpublished pure fn -> test=python/honest-check/conformance/probe_pure_target_is_callable_sibling_distribution.py::probe_pure_target_is_callable_sibling_distribution
"""HC-REF012 same-distribution sibling pure-call rule (Adam 2026-12-03, "a is a
sham, b is honest"; Shawna's tightening).

Four conditions always hold: the target module is in view, declares the function,
the function is the plain pure `fn` role (never the retired `edge`), and declares
no side effect. Then publication splits on distribution:

  - When the caller's and target's .hd paths share one parent directory AND that
    directory is in dist_roots (it holds a pyproject.toml), they are
    same-distribution siblings and the target is callable with NO entry or export.
  - Otherwise (different parent dirs, unknown path, or a shared dir NOT in
    dist_roots) the target must be published via a valid entry or export, or it
    is not callable.

Every Declaration is parsed from real .hd text through honest_design.read_hd;
`paths` and `dist_roots` are plain data. The predicate is called with all five
arguments and no mocks.
"""

from honest_design import read_hd


def _module(source):
    """Parse one .hd module from real source text."""
    return read_hd(source)["ok"]["modules"][0]


# --- The target modules, each parsed from real .hd text -----------------------

# utils declares `helper` as a plain pure fn with no side effects and exposes it
# through NO entry and NO export. Used by the sibling-true case, the
# cross-distribution-false case, and the shared-dir-not-a-dist-root case.
_UTILS_UNPUBLISHED = _module(
    "module utils\n"
    '  fn helper : () -> int note "an interior plain pure fn, unpublished"\n'
)

# utils declares `read_file` with one declared reads side effect: a side-effect
# seam, not a pure dependency, so it fails the no-side-effect always-condition
# even for a same-distribution sibling.
_UTILS_SIDE_EFFECTING = _module(
    "module utils\n"
    '  fn read_file : () -> bytes side_effect reads "file:data" note "reads a file"\n'
)

# utils declares no function named `absent`: a missing function fails the
# function-exists always-condition even for a same-distribution sibling.
_UTILS_MISSING = _module(
    "module utils\n"
    '  fn present : () -> int note "the only declared function"\n'
)

# utils declares `edgefn` with the retired `edge` role: fails the
# plain-pure-fn always-condition even for a same-distribution sibling.
_UTILS_EDGE = _module(
    "module utils\n"
    '  edge fn edgefn : () -> int note "retired edge surface"\n'
)

# honest-type declares `is_fault` as a plain pure fn with no side effects and
# PUBLISHES it through a valid entry. The honest-observe -> honest-type.is_fault
# cross-distribution published shape.
_HONEST_TYPE = _module(
    "module honest-type\n"
    '  fn is_fault : () -> bool note "returns true when the value is a fault"\n'
    '  entry "import honest_type" -> is_fault\n'
)


# --- The caller module. Its name is the `caller` arg; its .hd path is placed in
# `paths` per case to make it a sibling or a cross-distribution peer.
_CALLER = _module(
    "module caller\n"
    '  fn use : () -> int note "the calling module, writes the pure_call"\n'
)


# Directory layout, as plain data. Same-distribution siblings share _SHARED_DIR;
# the cross-distribution cases put caller and target under different parents.
_SHARED_DIR = "/repo/dist_a"
_CALLER_OTHER_DIR = "/repo/dist_caller"
_TARGET_OTHER_DIR = "/repo/dist_target"

_SHARED_CALLER_PATH = f"{_SHARED_DIR}/caller.hd"
_SHARED_UTILS_PATH = f"{_SHARED_DIR}/utils.hd"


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
    # 1. Same-distribution sibling, UNPUBLISHED plain pure fn: caller and target
    # .hd files share a parent dir that IS a distribution root. Callable with no
    # entry and no export. This is the non-trivial literal TRUE a return-False
    # stub cannot fake, and the exact case the revised carve-out adds.
    _case(
        label="sibling unpublished -> True",
        target="utils.helper",
        declarations={"caller": _CALLER, "utils": _UTILS_UNPUBLISHED},
        caller="caller",
        paths={"caller": _SHARED_CALLER_PATH, "utils": _SHARED_UTILS_PATH},
        dist_roots={_SHARED_DIR},
        expect=True,
    ),
    # 2. The SAME unpublished target, but CROSS-distribution: caller and target
    # .hd files are in different parent directories. Strict publication applies;
    # unpublished -> not callable.
    _case(
        label="same unpublished target, cross-distribution -> False",
        target="utils.helper",
        declarations={"caller": _CALLER, "utils": _UTILS_UNPUBLISHED},
        caller="caller",
        paths={
            "caller": f"{_CALLER_OTHER_DIR}/caller.hd",
            "utils": f"{_TARGET_OTHER_DIR}/utils.hd",
        },
        dist_roots={_CALLER_OTHER_DIR, _TARGET_OTHER_DIR},
        expect=False,
    ),
    # 3. Same-distribution sibling that declares a side effect: the no-side-effect
    # always-condition fails. A side-effecting target is a seam, not a pure dep.
    _case(
        label="sibling side-effecting -> False",
        target="utils.read_file",
        declarations={"caller": _CALLER, "utils": _UTILS_SIDE_EFFECTING},
        caller="caller",
        paths={"caller": _SHARED_CALLER_PATH, "utils": _SHARED_UTILS_PATH},
        dist_roots={_SHARED_DIR},
        expect=False,
    ),
    # 4. Same-distribution sibling the module does not declare (nonexistent):
    # the function-exists always-condition fails.
    _case(
        label="sibling nonexistent function -> False",
        target="utils.absent",
        declarations={"caller": _CALLER, "utils": _UTILS_MISSING},
        caller="caller",
        paths={"caller": _SHARED_CALLER_PATH, "utils": _SHARED_UTILS_PATH},
        dist_roots={_SHARED_DIR},
        expect=False,
    ),
    # 5. Same-distribution sibling whose role is the retired `edge`:
    # the plain-pure-fn always-condition fails.
    _case(
        label="sibling retired edge role -> False",
        target="utils.edgefn",
        declarations={"caller": _CALLER, "utils": _UTILS_EDGE},
        caller="caller",
        paths={"caller": _SHARED_CALLER_PATH, "utils": _SHARED_UTILS_PATH},
        dist_roots={_SHARED_DIR},
        expect=False,
    ),
    # 6. Shared parent directory that is NOT in dist_roots (no pyproject.toml),
    # with an unpublished target: the shared dir is no distribution root, the two
    # modules are not siblings, the strict cross-distribution path applies, and
    # an unpublished target is not callable.
    _case(
        label="shared dir not a distribution root -> False",
        target="utils.helper",
        declarations={"caller": _CALLER, "utils": _UTILS_UNPUBLISHED},
        caller="caller",
        paths={"caller": _SHARED_CALLER_PATH, "utils": _SHARED_UTILS_PATH},
        dist_roots=set(),
        expect=False,
    ),
    # 7. CROSS-distribution target that IS published via a valid entry (the
    # honest-observe -> honest-type.is_fault shape): different parent dirs, but
    # the target publishes is_fault through an entry, so strict publication is
    # satisfied -> callable. The second non-trivial literal TRUE.
    _case(
        label="cross-distribution published via entry -> True",
        target="honest-type.is_fault",
        declarations={"honest-observe": _CALLER, "honest-type": _HONEST_TYPE},
        caller="honest-observe",
        paths={
            "honest-observe": f"{_CALLER_OTHER_DIR}/honest-observe.hd",
            "honest-type": f"{_TARGET_OTHER_DIR}/honest-type.hd",
        },
        dist_roots={_CALLER_OTHER_DIR, _TARGET_OTHER_DIR},
        expect=True,
    ),
]


def probe_pure_target_is_callable_sibling_distribution():
    """A same-distribution sibling unpublished plain pure fn is callable with no
    entry or export; every other distribution/publication combination decides the
    strict way."""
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
