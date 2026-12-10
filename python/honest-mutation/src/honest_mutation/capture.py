"""Pure functions that turn what the mutation host saw into the records mutate_report takes."""

import errno as error_numbers


# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::splice_outcome -> feature=specs/features/honest-mutation.feature::splice_outcome names the first reason a change cannot be placed -> test=python/honest-mutation/conformance/probe_splice_outcome_first_reason.py::probe_splice_outcome_first_reason
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::splice_outcome -> feature=specs/features/honest-mutation.feature::splice_outcome returns NOTHING for a change that can run -> test=python/honest-mutation/conformance/probe_splice_outcome_runnable.py::probe_splice_outcome_runnable
# hd: splice_outcome
def splice_outcome(equal_text, location_known, text_matched):
    match (equal_text, location_known, text_matched):
        case (True, _, _):
            return {"observation": "unspliced", "cause": "no_change"}
        case (_, False, _):
            return {"observation": "unspliced", "cause": "unknown_site"}
        case (_, _, False):
            return {"observation": "unspliced", "cause": "original_mismatch"}
        case _:
            return None


# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::suite_outcome -> feature=specs/features/honest-mutation.feature::suite_outcome records bounds as undecided with their cause -> test=python/honest-mutation/conformance/probe_suite_outcome_bounds.py::probe_suite_outcome_bounds
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::suite_outcome -> feature=specs/features/honest-mutation.feature::suite_outcome never counts a worker or cleanup failure as caught -> test=python/honest-mutation/conformance/probe_suite_outcome_harness.py::probe_suite_outcome_harness
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::suite_outcome -> feature=specs/features/honest-mutation.feature::suite_outcome separates storage exhaustion from other operating system errors -> test=python/honest-mutation/conformance/probe_suite_outcome_storage.py::probe_suite_outcome_storage
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::suite_outcome -> feature=specs/features/honest-mutation.feature::suite_outcome tells a survivor from a catch -> test=python/honest-mutation/conformance/probe_suite_outcome_survivor_or_catch.py::probe_suite_outcome_survivor_or_catch
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::suite_outcome -> feature=specs/features/honest-mutation.feature::suite_outcome catches an operating system error that carries no number -> test=python/honest-mutation/conformance/probe_suite_outcome_oserror_without_number.py::probe_suite_outcome_oserror_without_number
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::suite_outcome -> feature=specs/features/honest-mutation.feature::suite_outcome records an unknown ending as a harness fault -> test=python/honest-mutation/conformance/probe_suite_outcome_unknown_ending.py::probe_suite_outcome_unknown_ending
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::suite_outcome -> feature=specs/features/honest-mutation.feature::suite_outcome never counts a fixture fault as caught -> test=python/honest-mutation/conformance/probe_suite_outcome_fixture_fault.py::probe_suite_outcome_fixture_fault
# hd: suite_outcome
def suite_outcome(ending, errno):
    match (ending, errno):
        case ("returned" | "exit_zero", _):
            return {"observation": "survived", "cause": None}
        case ("exit_nonzero" | "suite_exception", _):
            return {"observation": "caught", "cause": None}
        case ("alarm", _):
            return {"observation": "undecided", "cause": "time_bound"}
        case ("memory_error", _):
            return {"observation": "undecided", "cause": "memory_bound"}
        case ("storage_error", _) | ("os_error", error_numbers.ENOSPC | error_numbers.EDQUOT):
            return {"observation": "undecided", "cause": "storage_bound"}
        case ("os_error", _):
            return {"observation": "caught", "cause": None}
        case _:
            return {"observation": "undecided", "cause": "harness_fault"}


# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::parent_outcome -> feature=specs/features/honest-mutation.feature::parent_outcome reports a dead worker or failed channel as harness_fault before any bound -> test=python/honest-mutation/conformance/probe_parent_outcome_harness_first.py::probe_parent_outcome_harness_first
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::parent_outcome -> feature=specs/features/honest-mutation.feature::parent_outcome reports memory before the deadline for a live worker -> test=python/honest-mutation/conformance/probe_parent_outcome_memory_then_deadline.py::probe_parent_outcome_memory_then_deadline
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::parent_outcome -> feature=specs/features/honest-mutation.feature::parent_outcome returns NOTHING for a waiting result or a healthy busy worker -> test=python/honest-mutation/conformance/probe_parent_outcome_nothing.py::probe_parent_outcome_nothing
# hd: parent_outcome
def parent_outcome(has_result, alive, channel_failed, over_memory, past_deadline):
    # The order of the cases is the declared order of precedence.
    match (has_result, alive, channel_failed, over_memory, past_deadline):
        case (True, _, False, _, _):
            return None
        case (_, _, True, _, _) | (_, False, _, _, _):
            return {"observation": "undecided", "cause": "harness_fault"}
        case (_, _, _, True, _):
            return {"observation": "undecided", "cause": "memory_bound"}
        case (_, _, _, _, True):
            return {"observation": "undecided", "cause": "time_bound"}
        case _:
            return None


# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::new_candidate -> feature=specs/features/honest-mutation.feature::new_candidate records every generated change including one that cannot run -> test=python/honest-mutation/conformance/probe_new_candidate_every_change.py::probe_new_candidate_every_change
# hd: new_candidate
def new_candidate(unit, change_kind, location, original, replacement, label, span, splice):
    return {"unit": unit, "change_kind": change_kind, "location": location, "original": original, "replacement": replacement, "label": label, "span": span, "splice": splice}


# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::baseline_outcome -> feature=specs/features/honest-mutation.feature::baseline_outcome maps the unchanged suite's observation -> test=python/honest-mutation/conformance/probe_baseline_outcome_mapping.py::probe_baseline_outcome_mapping
# hd: baseline_outcome
def baseline_outcome(outcome):
    return {"survived": "passed", "caught": "failed", "undecided": "undecided"}[outcome["observation"]]


# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::excuses -> feature=specs/features/honest-mutation.feature::excuses accepts a declared survivor or declared time or memory bound -> test=python/honest-mutation/conformance/probe_excuses_declared.py::probe_excuses_declared
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::excuses -> feature=specs/features/honest-mutation.feature::excuses refuses infrastructure faults and everything undeclared -> test=python/honest-mutation/conformance/probe_excuses_refusals.py::probe_excuses_refusals
# hd: excuses
def excuses(outcome, declared):
    match (declared, outcome["observation"], outcome["cause"]):
        case (True, "survived", _) | (True, "undecided", "time_bound" | "memory_bound"):
            return True
        case _:
            return False


# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::repeats_located -> feature=specs/features/honest-mutation.feature::repeats_located is true when one located identity occurs twice -> test=python/honest-mutation/conformance/probe_repeats_located_twice.py::probe_repeats_located_twice
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::repeats_located -> feature=specs/features/honest-mutation.feature::repeats_located tells two identities apart by any one identity value -> test=python/honest-mutation/conformance/probe_repeats_located_one_value_differs.py::probe_repeats_located_one_value_differs
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::repeats_located -> feature=specs/features/honest-mutation.feature::repeats_located ignores the values outside the identity -> test=python/honest-mutation/conformance/probe_repeats_located_outside_identity.py::probe_repeats_located_outside_identity
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::repeats_located -> feature=specs/features/honest-mutation.feature::repeats_located never repeats an unlocated candidate and drops nothing -> test=python/honest-mutation/conformance/probe_repeats_located_unlocated.py::probe_repeats_located_unlocated
# hd: repeats_located
def repeats_located(candidates):
    identities = []
    for candidate in candidates:
        match candidate["span"]:
            case None:
                pass
            case span:
                identities.append((candidate["unit"], candidate["change_kind"], span["start_byte"], span["end_byte"], candidate["original"], candidate["replacement"]))
    return len(set(identities)) < len(identities)


# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::capture_change -> feature=specs/features/honest-mutation.feature::capture_change copies the candidate and takes the run outcome -> test=python/honest-mutation/conformance/probe_capture_change_copies.py::probe_capture_change_copies
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::capture_change -> feature=specs/features/honest-mutation.feature::capture_change lets the splice outcome win and marks an unstarted change not_run -> test=python/honest-mutation/conformance/probe_capture_change_splice_wins.py::probe_capture_change_splice_wins
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::capture_change -> feature=specs/features/honest-mutation.feature::capture_change keeps the law only for caught -> test=python/honest-mutation/conformance/probe_capture_change_keeps_law_only_for_caught.py::probe_capture_change_keeps_law_only_for_caught
# hd: capture_change
def capture_change(candidate, outcome, law):
    match (candidate["splice"], outcome):
        case (None, None):
            seen = {"observation": "not_run", "cause": None}
        case (None, ran):
            seen = ran
        case (splice, _):
            seen = splice
    match seen["observation"]:
        case "caught":
            named = law
        case _:
            named = None
    captured = {"unit": candidate["unit"], "change_kind": candidate["change_kind"], "span": candidate["span"], "location": candidate["location"], "original": candidate["original"], "replacement": candidate["replacement"], "label": candidate["label"], "observation": seen["observation"], "cause": seen["cause"], "law": named}
    match candidate:
        case {"shared_run": leader}:
            captured["shared_run"] = leader
    return captured


# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::capture_run -> feature=specs/features/honest-mutation.feature::capture_run keeps one entry per candidate by position -> test=python/honest-mutation/conformance/probe_capture_run_by_position.py::probe_capture_run_by_position
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::capture_run -> feature=specs/features/honest-mutation.feature::capture_run keeps the inventory when the baseline did not pass -> test=python/honest-mutation/conformance/probe_capture_run_failed_baseline.py::probe_capture_run_failed_baseline
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::capture_run -> feature=specs/features/honest-mutation.feature::capture_run reads laws by position -> test=python/honest-mutation/conformance/probe_capture_run_reads_laws_by_position.py::probe_capture_run_reads_laws_by_position
# hd: capture_run
def capture_run(baseline, candidates, outcomes, laws, unparsed, gate_status, stopped):
    # Outcomes are keyed by position because labels can repeat.
    changes = [capture_change(candidate, outcomes.get(position), laws.get(position)) for position, candidate in enumerate(candidates)]
    return {"baseline": baseline, "changes": changes, "gate_status": gate_status, "stopped": stopped, "unparsed": unparsed}
