# scenario: run_suite warns at most once per link and effect kind across every generated input
# inherits: hd=python/honest-test/honest-test.hd::run_suite -> feature=specs/features/honest-test.feature::run_suite warns at most once per link and effect kind across every generated input
# hd: python/honest-test/honest-test.hd::run_suite
#   Scenario: run_suite warns at most once per link and effect kind across every generated input
#     Given five adopter links, each accepting an action Set of two members
#     And link "io_later" performs I/O only on the later input
#     And link "nondeterminism_later" performs nondeterminism only on the later input
#     And link "disjoint_effects" performs I/O on one input and nondeterminism on the other input
#     And link "repeated_io" performs I/O on both inputs
#     And link "pure" performs no effect on either input
#     When run_suite drives both effect monitors over every generated input of each link
#     Then link "io_later" yields one I/O warning
#     And link "nondeterminism_later" yields one nondeterminism warning
#     And link "disjoint_effects" yields two warnings, one I/O and one nondeterminism
#     And link "repeated_io" yields one I/O warning, not two
#     And link "pure" yields zero warnings
#     And the five links together yield five warnings: one, one, two, one and zero
#     And the test covers every declared input of every link, so the warning counts are not inflated by the number of inputs
def probe_run_suite_4t5() -> list[str]:
    import os
    import sys
    import tempfile
    from pathlib import Path

    from _cleanup_control import run_suite

    header = (
        "import time\n"
        "from honest_type import vocabulary, link\n"
        "access = vocabulary({\"action\": {\"a\", \"z\"}})\n"
        "@link(accepts=access)\n"
        "def subject(manifest):\n"
    )
    io_effect = "open(__file__).close()"
    nd_effect = "time.time()"
    # Each case: link name -> (body lines, expected io warnings, expected nondeterminism warnings).
    cases = {
        "io_later": (
            [f"    if manifest[\"action\"] == \"z\":", f"        {io_effect}", "    return manifest"],
            1, 0,
        ),
        "nondeterminism_later": (
            [f"    if manifest[\"action\"] == \"z\":", f"        {nd_effect}", "    return manifest"],
            0, 1,
        ),
        "disjoint_effects": (
            [f"    if manifest[\"action\"] == \"a\":", f"        {io_effect}",
             "    else:", f"        {nd_effect}", "    return manifest"],
            1, 1,
        ),
        "repeated_io": (
            [f"    {io_effect}", "    return manifest"],
            1, 0,
        ),
        "pure": (
            ["    return manifest"],
            0, 0,
        ),
    }

    failures: list[str] = []
    total_warnings = 0
    original_cwd = os.getcwd()
    for name, (body, want_io, want_nd) in cases.items():
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            scan = root / "scan"
            scan.mkdir()
            fixture = f"_honest_4t5_{name}"
            (root / f"{fixture}.py").write_text(header + "\n".join(body) + "\n", encoding="utf-8")
            # Import the real adopter declaration without enqueueing nested source mutants.
            (scan / "adopter.py").write_text(f"from {fixture} import access, subject\n", encoding="utf-8")
            search_path = list(sys.path)
            sys.path.insert(0, work)
            os.chdir(work)
            try:
                report = run_suite(str(scan))
            finally:
                os.chdir(original_cwd)
                sys.path[:] = search_path
                sys.modules.pop(fixture, None)
        if report["mutation_total"] != 0:
            failures.append(f"{name}: the monitor fixture unexpectedly queued source mutants")
        warnings = report["warnings"]
        total_warnings += warnings
        if warnings != want_io + want_nd:
            failures.append(f"{name}: expected {want_io + want_nd} warnings, got {warnings}")
        vocabulary_coverage = report["coverage"]["vocabularies"]["0"]
        if vocabulary_coverage["total"] != 2 or vocabulary_coverage["exercised"] != 2:
            failures.append(
                f"{name}: expected 2 of 2 action members exercised, got "
                f"{vocabulary_coverage['exercised']} of {vocabulary_coverage['total']}"
            )
        if vocabulary_coverage["pct"] != 100:
            failures.append(f"{name}: expected 100 percent coverage, got {vocabulary_coverage['pct']}")

    if total_warnings != 5:
        failures.append(
            f"five links together: expected 5 warnings (one, one, two, one and zero), got {total_warnings}"
        )
    return failures


def run():
    failures = probe_run_suite_4t5()
    for failure in failures:
        print(f"FAIL probe_run_suite_4t5: {failure}")
    return int(bool(failures))
