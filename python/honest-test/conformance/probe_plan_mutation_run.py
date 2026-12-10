# scenario: plan_mutation_run returns an empty plan when no files are given
# inherits: hd=python/honest-test/honest-test-pure.hd::plan_mutation_run -> feature=specs/features/honest-test.feature::plan_mutation_run returns an empty plan when no files are given
# scenario: plan_mutation_run keeps empty files between files that have edits
# inherits: hd=python/honest-test/honest-test-pure.hd::plan_mutation_run -> feature=specs/features/honest-test.feature::plan_mutation_run keeps empty files between files that have edits
# scenario: plan_mutation_run keeps applied edits in candidate order
# inherits: hd=python/honest-test/honest-test-pure.hd::plan_mutation_run -> feature=specs/features/honest-test.feature::plan_mutation_run keeps applied edits in candidate order
# scenario: plan_mutation_run refuses with the first refusal in file order and candidate order
# inherits: hd=python/honest-test/honest-test-pure.hd::plan_mutation_run -> feature=specs/features/honest-test.feature::plan_mutation_run refuses with the first refusal in file order and candidate order
"""Probe for plan_mutation_run (section 9.6), run standalone: uv run python probe_plan_mutation_run.py

Provenance
    # hd: python/honest-test/honest-test-pure.hd::plan_mutation_run
    Scenario: plan_mutation_run returns an empty plan when no files are given
    Scenario: plan_mutation_run keeps empty files between files that have edits
    Scenario: plan_mutation_run keeps applied edits in candidate order
    Scenario Outline: plan_mutation_run refuses with the first refusal in file order and candidate order
    Singleton refusal: one file with one refused application, which separates a "more than one refusal" threshold from "any refusal".

No mocks. Every input is a literal plain-data record shaped like the declared types
SourceApplications, MutationApplication, AppliedEdit and MutationRefusal. The function is
imported inside run(), so the native suite logs the missing function as the expected red.
"""
import sys

REMEDY = "regenerate the mutants from the current source and rerun"


def _get(record, name):
    if isinstance(record, dict):
        return record[name]
    return getattr(record, name)


def _edit(source, start, end, original, replacement):
    mutated = source[:start] + replacement + source[end:]
    return {
        "source": mutated,
        "span": {"start_byte": start, "end_byte": end},
        "original": original,
        "replacement": replacement,
    }


def _accepted(source, start, end, original, replacement):
    return {"edits": [_edit(source, start, end, original, replacement)], "refusals": []}


def _refused(reason, location):
    return {"edits": [], "refusals": [{"reason": reason, "location": location}]}


SRC_A = "x = a > 1\ny = b + 2\nz = c - 3\n"
SRC_B = "def f():\n    return 0\n"
SRC_C = "ok = True\n"


def _a_three_accepted():
    return {
        "source": SRC_A,
        "applications": [
            _accepted(SRC_A, 6, 7, ">", ">="),
            _accepted(SRC_A, 16, 17, "+", "-"),
            _accepted(SRC_A, 26, 27, "-", "+"),
        ],
    }


def _assert_fault(result, reason, location, forbidden_reasons, forbidden_locations):
    problem = _get(result, "problem")
    remedy = _get(result, "remedy")
    expected = "mutation refused: " + reason + " at " + location
    assert problem == expected, "problem was " + repr(problem) + ", expected " + repr(expected)
    assert remedy == REMEDY, "remedy was " + repr(remedy) + ", expected " + repr(REMEDY)
    for other in forbidden_reasons:
        assert other not in problem, "problem names the later reason " + other
    for other in forbidden_locations:
        assert other not in problem, "problem names the later location " + other


def _is_plan(result):
    try:
        _get(result, "runnable")
        return True
    except (KeyError, AttributeError):
        return False


def _check_empty():
    from honest_test.mutation_spans import plan_mutation_run

    result = plan_mutation_run([])
    assert _is_plan(result), "expected a plan, got " + repr(result)
    assert list(_get(result, "runnable")) == [], "plan is not empty: " + repr(result)


def _check_empty_file_preserved():
    from honest_test.mutation_spans import plan_mutation_run

    files = [
        {"source": SRC_A, "applications": [_accepted(SRC_A, 6, 7, ">", ">=")]},
        {"source": SRC_B, "applications": []},
        {"source": SRC_C, "applications": [_accepted(SRC_C, 5, 9, "True", "False")]},
    ]
    result = plan_mutation_run(files)
    assert _is_plan(result), "expected a plan, got " + repr(result)
    runnable = list(_get(result, "runnable"))
    assert [_get(r, "source") for r in runnable] == [SRC_A, SRC_B, SRC_C], "source order lost"
    assert list(_get(runnable[1], "edits")) == [], "b.py gained edits"
    assert len(list(_get(runnable[0], "edits"))) == 1
    assert len(list(_get(runnable[2], "edits"))) == 1


def _check_edit_order():
    from honest_test.mutation_spans import plan_mutation_run

    file_a = _a_three_accepted()
    result = plan_mutation_run([file_a])
    assert _is_plan(result), "expected a plan, got " + repr(result)
    runnable = list(_get(result, "runnable"))
    assert len(runnable) == 1
    edits = list(_get(runnable[0], "edits"))
    expected = [app["edits"][0] for app in file_a["applications"]]
    assert edits == expected, "edits are not in candidate order: " + repr(edits)
    assert [_get(e, "replacement") for e in edits] == [">=", "-", "+"]


def _check_first_refusal(first_reason, later_reason, other_file_reason):
    from honest_test.mutation_spans import plan_mutation_run

    files = [
        {
            "source": SRC_A,
            "applications": [
                _accepted(SRC_A, 6, 7, ">", ">="),
                _refused(first_reason, "a.py:2:5"),
                _refused(later_reason, "a.py:3:5"),
            ],
        },
        {"source": SRC_B, "applications": [_refused(other_file_reason, "b.py:2:12")]},
    ]
    result = plan_mutation_run(files)
    assert not _is_plan(result), "expected a fault, got a plan: " + repr(result)
    forbidden = [r for r in (later_reason, other_file_reason) if r != first_reason]
    _assert_fault(result, first_reason, "a.py:2:5", forbidden, ["a.py:3:5", "b.py:2:12"])


def _check_singleton_refusal():
    from honest_test.mutation_spans import plan_mutation_run

    files = [{"source": SRC_C, "applications": [_refused("stale_index", "c.py:1:6")]}]
    result = plan_mutation_run(files)
    assert not _is_plan(result), "a single refusal produced a plan: " + repr(result)
    _assert_fault(result, "stale_index", "c.py:1:6", [], [])


def _check_refusal_after_clean_files():
    from honest_test.mutation_spans import plan_mutation_run

    files = [
        {"source": SRC_A, "applications": [_accepted(SRC_A, 6, 7, ">", ">=")]},
        {"source": SRC_B, "applications": [_refused("original_mismatch", "b.py:2:12")]},
    ]
    result = plan_mutation_run(files)
    assert not _is_plan(result), "refusal in the last file produced a plan: " + repr(result)
    _assert_fault(result, "original_mismatch", "b.py:2:12", [], [])


def run():
    checks = [
        ("empty plan when no files are given", _check_empty),
        ("empty files stay between files that have edits", _check_empty_file_preserved),
        ("applied edits stay in candidate order", _check_edit_order),
        ("first refusal wins: stale_index before original_mismatch",
         lambda: _check_first_refusal("stale_index", "original_mismatch", "unknown_location")),
        ("first refusal wins: original_mismatch before stale_index",
         lambda: _check_first_refusal("original_mismatch", "stale_index", "unknown_location")),
        ("singleton refusal still refuses", _check_singleton_refusal),
        ("refusal in the last file still refuses", _check_refusal_after_clean_files),
    ]
    failures = []
    for name, check in checks:
        try:
            check()
            print("PASS " + name)
        except Exception as exc:  # the probe reports every red, including the missing function
            failures.append(name)
            print("FAIL " + name + ": " + type(exc).__name__ + ": " + str(exc))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(run())
