# scenario: distribution_dependencies deduplicates repeated seams and pure calls
# inherits: hd=python/honest-check/honest-check.hd::distribution_dependencies -> feature=specs/features/honest-check.feature::distribution_dependencies deduplicates repeated seams and pure calls
"""Repeated seams and pure calls credit each loaded target sibling once."""

_DECLARATIONS = (
    "module app\n  layer correctness\n",
    "module worker\n  layer correctness\n"
    '  reader fn load : () -> int side_effect reads "door.open"'
    ' side_effect reads "door.open" note "Loads data."\n'
    '  fn read : () -> int pure_call "door.answer" pure_call "door.answer"'
    ' note "Reads the answer."\n',
    "module data\n  layer correctness\n",
    "module door\n  layer correctness\n"
    '  boundary_in fn open : () -> int side_effect reads "file:data" note "Opens data."\n'
    '  fn answer : () -> int note "Returns the answer."\n'
    '  entry "import door.answer" -> answer\n',
)


def probe_dependency_deduplication() -> list[str]:
    """Require the exact set of covered sibling names."""
    try:  # honest: ignore HC-P002: report an unavailable contract at the probe boundary
        from honest_check.seams import distribution_dependencies
    except ImportError as exc:
        return [f"cannot import distribution_dependencies: {exc}"]

    from honest_design import read_hd

    modules = [read_hd(source)["ok"]["modules"][0] for source in _DECLARATIONS]
    declarations = {module["name"]: module for module in modules}
    paths = {
        "app": "packages/app/app.hd",
        "worker": "packages/app/worker.hd",
        "data": "packages/data/data.hd",
        "door": "packages/data/door.hd",
    }
    calls_by_module = {
        "worker": [
            {"caller": "read", "target": "door.answer", "module": "door", "status": "resolved"},
            {"caller": "read", "target": "door.answer", "module": "door", "status": "resolved"},
        ],
    }
    actual = distribution_dependencies("app", declarations, paths, calls_by_module)
    return [
        f"distribution_dependencies returned {result!r}, expected the set of 'data' and 'door'"
        for result in filter(lambda result: result != {"data", "door"}, (actual,))
    ]
