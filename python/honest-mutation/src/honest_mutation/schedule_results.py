"""Plan jobs, tally results, and report the mutation verdict."""

import io
import os
import re
import sys
from .capture import baseline_outcome
from .capture import capture_run
from .capture import excuses
from .capture import new_candidate
from .capture import parent_outcome
from .capture import repeats_located
from .capture import splice_outcome
from .capture import suite_outcome

# inherits: hd=python/honest-mutation/honest-mutation.hd::only_repeat_fails -> feature=specs/features/honest-mutation.feature::only_repeat_fails is false when anything else fails the gate -> test=python/honest-mutation/conformance/probe_only_repeat_fails_false.py::probe_only_repeat_fails_false
# inherits: hd=python/honest-mutation/honest-mutation.hd::only_repeat_fails -> feature=specs/features/honest-mutation.feature::only_repeat_fails is true when a repeated identity is the one failure -> test=python/honest-mutation/conformance/probe_only_repeat_fails_true.py::probe_only_repeat_fails_true
# hd: only_repeat_fails
def only_repeat_fails(inventory, tally, baseline, record_readable, stopped):
    judged = tally["caught"] + tally["set_aside"] + len(tally["undeclared"]) + len(tally["undecided"])
    return (
        repeats_located(inventory["candidates"])
        and baseline["observation"] == "survived"
        and record_readable
        and stopped is None
        and not (inventory["unparsed"] or tally["undeclared"] or tally["unspliced"])
        and all(entry["excused"] for entry in tally["undecided"])
        and tally["total"] == judged
    )


# inherits: hd=python/honest-mutation/honest-mutation.hd::print_record_fault -> feature=specs/features/honest-mutation.feature::print_record_fault encodes the line with the stream's own encoding and error handler -> test=python/honest-mutation/conformance/probe_print_record_fault_encoding.py::probe_print_record_fault_encoding
# inherits: hd=python/honest-mutation/honest-mutation.hd::print_record_fault -> feature=specs/features/honest-mutation.feature::print_record_fault absorbs a stderr flush that fails -> test=python/honest-mutation/conformance/probe_print_record_fault_flush_fails.py::probe_print_record_fault_flush_fails
# inherits: hd=python/honest-mutation/honest-mutation.hd::print_record_fault -> feature=specs/features/honest-mutation.feature::print_record_fault writes the one set-aside record line to stderr -> test=python/honest-mutation/conformance/probe_print_record_fault_line.py::probe_print_record_fault_line
# inherits: hd=python/honest-mutation/honest-mutation.hd::print_record_fault -> feature=specs/features/honest-mutation.feature::print_record_fault loses the line on an absent, closed or unencodable stderr -> test=python/honest-mutation/conformance/probe_print_record_fault_lost.py::probe_print_record_fault_lost
# inherits: hd=python/honest-mutation/honest-mutation.hd::print_record_fault -> feature=specs/features/honest-mutation.feature::print_record_fault raises an error the delivery rule does not name -> test=python/honest-mutation/conformance/probe_print_record_fault_other_error.py::probe_print_record_fault_other_error
# inherits: hd=python/honest-mutation/honest-mutation.hd::print_record_fault -> feature=specs/features/honest-mutation.feature::print_record_fault absorbs a stderr write that fails -> test=python/honest-mutation/conformance/probe_print_record_fault_write_fails.py::probe_print_record_fault_write_fails
# hd: print_record_fault
def print_record_fault(module):
    line = f"mutate: honest-{module} — set-aside record honest-{module}/conformance/mutants_setaside.json is malformed or cannot be read, so the run has no usable approvals and the gate does not pass.\n"
    match sys.stderr:
        case None:
            pass
        case target:
            try:
                target.flush()
                try:
                    descriptor = target.fileno()
                except io.UnsupportedOperation:
                    target.write(line)
                    target.flush()
                else:
                    remaining = memoryview(line.encode(target.encoding, target.errors))
                    while remaining:
                        remaining = remaining[os.write(descriptor, remaining):]
            except (OSError, ValueError):
                pass


# inherits: hd=python/honest-mutation/honest-mutation.hd::print_repeat -> feature=specs/features/honest-mutation.feature::print_repeat loses the line on an absent or closed stderr -> test=python/honest-mutation/conformance/probe_print_repeat_absent_closed.py::probe_print_repeat_absent_closed
# inherits: hd=python/honest-mutation/honest-mutation.hd::print_repeat -> feature=specs/features/honest-mutation.feature::print_repeat absorbs a stderr flush that fails -> test=python/honest-mutation/conformance/probe_print_repeat_flush_fails.py::probe_print_repeat_flush_fails
# inherits: hd=python/honest-mutation/honest-mutation.hd::print_repeat -> feature=specs/features/honest-mutation.feature::print_repeat writes the one repeated-identity line to stderr -> test=python/honest-mutation/conformance/probe_print_repeat_line.py::probe_print_repeat_line
# inherits: hd=python/honest-mutation/honest-mutation.hd::print_repeat -> feature=specs/features/honest-mutation.feature::print_repeat absorbs a stderr write that fails -> test=python/honest-mutation/conformance/probe_print_repeat_write_fails.py::probe_print_repeat_write_fails
# hd: print_repeat
def print_repeat(module):
    line = f"mutate: honest-{module} — repeated located identity: the generator produced one located identity more than once, so the harness cannot tell those changes apart and the gate does not pass.\n"
    match sys.stderr:
        case None:
            pass
        case target:
            try:
                target.flush()
                try:
                    descriptor = target.fileno()
                except io.UnsupportedOperation:
                    target.write(line)
                    target.flush()
                else:
                    remaining = memoryview(line.encode(target.encoding, target.errors))
                    while remaining:
                        remaining = remaining[os.write(descriptor, remaining):]
            except (OSError, ValueError):
                pass


# inherits: hd=python/honest-mutation/honest-mutation.hd::close_run -> feature=specs/features/honest-mutation.feature::close_run fails with advice when any failed module fails by more than a repeat -> test=python/honest-mutation/conformance/probe_close_run_advises.py::probe_close_run_advises
# inherits: hd=python/honest-mutation/honest-mutation.hd::close_run -> feature=specs/features/honest-mutation.feature::close_run passes a run with no failed module and advises -> test=python/honest-mutation/conformance/probe_close_run_no_failure.py::probe_close_run_no_failure
# inherits: hd=python/honest-mutation/honest-mutation.hd::close_run -> feature=specs/features/honest-mutation.feature::close_run fails without advice when every failed module fails by a repeat alone -> test=python/honest-mutation/conformance/probe_close_run_repeat_only.py::probe_close_run_repeat_only
# hd: close_run
def close_run(repeat_only):
    return {"status": int(bool(repeat_only)), "advise": not (repeat_only and all(repeat_only))}


# inherits: hd=python/honest-mutation/honest-mutation.hd::addresses_admitted -> feature=specs/features/honest-mutation.feature::addresses_admitted admits exactly the listed loopback addresses -> test=python/honest-mutation/conformance/probe_replication_fixture_protocol.py::probe_replication_fixture_protocol
# hd: addresses_admitted
def addresses_admitted(listed, addresses, fixture):
    match listed:
        case None:
            return False
    match (set(addresses) == set(listed) and len(set(addresses.values())) == len(addresses), bool(addresses), fixture):
        case (False, _, _) | (_, True, None):
            return False
    found = [re.fullmatch(r"http://127\.0\.0\.1:([0-9]{1,5})", address) for address in addresses.values()]
    return all(match is not None and 1 <= int(match[1]) <= 65535 for match in found)


# inherits: hd=python/honest-mutation/honest-mutation.hd::bind_addresses -> feature=specs/features/honest-mutation.feature::bind_addresses answers only verified primaries of this job -> test=python/honest-mutation/conformance/probe_replication_fixture_protocol.py::probe_replication_fixture_protocol
# hd: bind_addresses
def bind_addresses(laws, held, directory):
    match held["fault"]:
        case None:
            pass
        case fault:
            return {"addresses": {}, "fault": fault}
    rows = held["primaries"]
    exact = (
        sorted(row["law"] for row in rows) == sorted(laws)
        and len({row["port"] for row in rows}) == len(rows)
        and all(row["directory"] == os.path.join(directory, f"primary-{row['law']}") and row["address"] == f"http://127.0.0.1:{row['port']}" for row in rows)
    )
    match exact:
        case True:
            return {"addresses": {row["law"]: row["address"] for row in rows}, "fault": None}
    return {"addresses": {}, "fault": {"code": "binding_refused", "advice": "the primaries held for this job do not match its laws"}}


# inherits: hd=python/honest-mutation/honest-mutation.hd::build_inventory -> feature=specs/features/honest-mutation.feature::build_inventory keeps every generated change and makes jobs for those that can run -> test=python/honest-mutation/conformance/probe_build_inventory_every_change.py::probe_build_inventory_every_change
# inherits: hd=python/honest-mutation/honest-mutation.hd::build_inventory -> feature=specs/features/honest-mutation.feature::build_inventory keeps a change listed twice as two candidates that repeat a located identity -> test=python/honest-mutation/conformance/probe_build_inventory_listed_twice.py::probe_build_inventory_listed_twice
# inherits: hd=python/honest-mutation/honest-mutation.hd::build_inventory -> feature=specs/features/honest-mutation.feature::build_inventory keeps a change whose numeric range is missing as a candidate with no job -> test=python/honest-mutation/conformance/probe_build_inventory_unknown_site.py::probe_build_inventory_unknown_site
# inherits: hd=python/honest-mutation/honest-mutation.hd::build_inventory -> feature=specs/features/honest-mutation.feature::build_inventory shares execution for verified physical edits while retaining all candidate labels -> test=python/honest-mutation/conformance/probe_build_inventory_exact_groups.py::probe_build_inventory_exact_groups
# inherits: hd=python/honest-mutation/honest-mutation.hd::build_inventory -> feature=specs/features/honest-mutation.feature::build_inventory splices verified numeric byte ranges without interpreting the display label -> test=python/honest-mutation/conformance/probe_build_inventory_direct_ranges.py::probe_build_inventory_direct_ranges
# hd: build_inventory
def build_inventory(sources, parsed):
    candidates, jobs = [], []
    for source in filter(lambda source: source["unit"] in parsed["changes"], sources):
        unit = source["unit"]
        data = source["text"].encode("utf-8")
        leaders = {}
        for change in parsed["changes"][unit]:
            location, original, replacement = change["location"], change["original"], change["replacement"]
            match change.get("span"):
                case {"start_byte": bool()} | {"end_byte": bool()}:
                    valid, matched = False, False
                case {"start_byte": int() as start, "end_byte": int() as end}:
                    valid = 0 <= start <= end <= len(data) and not any(
                        byte & 0xC0 == 0x80 for byte in data[start:start + 1] + data[end:end + 1]
                    )
                    matched = valid and data[start:end] == original.encode("utf-8")
                case _:
                    valid, matched = False, False
            match matched:
                case True:
                    span = {"start_byte": start, "end_byte": end}
                case False:
                    span = None
            splice = splice_outcome(replacement == original, valid, matched)
            label = f"{unit}:{change['change_kind']} {original}->{replacement}@{location}"
            position = len(candidates)
            candidate = new_candidate(unit, change["change_kind"], location, original, replacement, label, span, splice)
            match splice:
                case None:
                    start, end = span["start_byte"], span["end_byte"]
                    key = (start, end, original, replacement)
                    match key in leaders:
                        case True:
                            leader = leaders[key]
                            candidates[leader]["shared_run"] = leader
                            candidate["shared_run"] = leader
                        case False:
                            leaders[key] = position
                            changed = data[:start] + replacement.encode("utf-8") + data[end:]
                            jobs.append({"position": position, "fqmn": source["fqmn"], "path": source["path"], "source": changed.decode("utf-8")})
            candidates.append(candidate)
    return {"candidates": candidates, "jobs": jobs, "unparsed": parsed["unparsed"]}


# inherits: hd=python/honest-mutation/honest-mutation.hd::share_results -> feature=specs/features/honest-mutation.feature::share_results copies the first observation only to siblings in the group -> test=python/honest-mutation/conformance/probe_share_results.py::probe_share_results
# hd: share_results
def share_results(inventory, results):
    expanded = dict(results)
    for position, candidate in enumerate(inventory["candidates"]):
        match candidate:
            case {"shared_run": leader}:
                match leader in results:
                    case True:
                        expanded[position] = results[leader]
    return expanded


# inherits: hd=python/honest-mutation/honest-mutation.hd::start_schedule -> feature=specs/features/honest-mutation.feature::start_schedule is done at once with no jobs -> test=python/honest-mutation/conformance/probe_start_schedule_no_jobs.py::probe_start_schedule_no_jobs
# inherits: hd=python/honest-mutation/honest-mutation.hd::start_schedule -> feature=specs/features/honest-mutation.feature::start_schedule makes every job pending and spawns no more workers than jobs -> test=python/honest-mutation/conformance/probe_start_schedule_pending_and_spawns.py::probe_start_schedule_pending_and_spawns
# inherits: hd=python/honest-mutation/honest-mutation.hd::start_schedule -> feature=specs/features/honest-mutation.feature::start_schedule has no laws yet -> test=python/honest-mutation/conformance/probe_start_schedule_has_no_laws.py::probe_start_schedule_has_no_laws
# hd: start_schedule
def start_schedule(jobs, workers):
    numbers = list(range(min(workers, len(jobs))))
    actions = [{"kind": "spawn", "worker": number, "job": None} for number in numbers]
    return {"pending": list(jobs), "idle": numbers, "busy": {}, "outcomes": {}, "reasons": {}, "laws": {}, "actions": actions, "done": not jobs}


# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_schedule -> feature=specs/features/honest-mutation.feature::advance_schedule records the host's reason for each bound -> test=python/honest-mutation/conformance/probe_advance_schedule_bound_reasons.py::probe_advance_schedule_bound_reasons
# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_schedule -> feature=specs/features/honest-mutation.feature::advance_schedule records a bound for a live worker over its memory cap or past its deadline -> test=python/honest-mutation/conformance/probe_advance_schedule_bounds.py::probe_advance_schedule_bounds
# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_schedule -> feature=specs/features/honest-mutation.feature::advance_schedule keeps a delivered result although the worker has since ended -> test=python/honest-mutation/conformance/probe_advance_schedule_delivered_then_ended.py::probe_advance_schedule_delivered_then_ended
# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_schedule -> feature=specs/features/honest-mutation.feature::advance_schedule tells a storage fault from a catch by the error number -> test=python/honest-mutation/conformance/probe_advance_schedule_error_number.py::probe_advance_schedule_error_number
# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_schedule -> feature=specs/features/honest-mutation.feature::advance_schedule reaps a live worker that delivered a result whatever ending it reports -> test=python/honest-mutation/conformance/probe_advance_schedule_keeps_live_worker.py::probe_advance_schedule_keeps_live_worker
# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_schedule -> feature=specs/features/honest-mutation.feature::advance_schedule judges liveness before memory and deadline -> test=python/honest-mutation/conformance/probe_advance_schedule_liveness_first.py::probe_advance_schedule_liveness_first
# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_schedule -> feature=specs/features/honest-mutation.feature::advance_schedule records a delivered message's reason -> test=python/honest-mutation/conformance/probe_advance_schedule_message_reason.py::probe_advance_schedule_message_reason
# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_schedule -> feature=specs/features/honest-mutation.feature::advance_schedule judges refused workers without a Sight after those with one -> test=python/honest-mutation/conformance/probe_advance_schedule_refused_after_sights.py::probe_advance_schedule_refused_after_sights
# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_schedule -> feature=specs/features/honest-mutation.feature::advance_schedule treats a refused send as a failed channel -> test=python/honest-mutation/conformance/probe_advance_schedule_refused_send.py::probe_advance_schedule_refused_send
# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_schedule -> feature=specs/features/honest-mutation.feature::advance_schedule judges a refused worker that has no Sight -> test=python/honest-mutation/conformance/probe_advance_schedule_refused_without_sight.py::probe_advance_schedule_refused_without_sight
# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_schedule -> feature=specs/features/honest-mutation.feature::advance_schedule disposes of a worker the parent judged and names the judged job on its reap -> test=python/honest-mutation/conformance/probe_advance_schedule_replaces_judged.py::probe_advance_schedule_replaces_judged
# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_schedule -> feature=specs/features/honest-mutation.feature::advance_schedule sends pending jobs to idle workers and is done when none remain -> test=python/honest-mutation/conformance/probe_advance_schedule_sends_and_finishes.py::probe_advance_schedule_sends_and_finishes
# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_schedule -> feature=specs/features/honest-mutation.feature::advance_schedule spawns only as many new processes as there are pending jobs without an idle number -> test=python/honest-mutation/conformance/probe_advance_schedule_spawns_only_needed.py::probe_advance_schedule_spawns_only_needed
# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_schedule -> feature=specs/features/honest-mutation.feature::advance_schedule counts equality as inside each bound -> test=python/honest-mutation/conformance/probe_advance_schedule_strict_bounds.py::probe_advance_schedule_strict_bounds
# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_schedule -> feature=specs/features/honest-mutation.feature::advance_schedule leaves a busy worker with neither a Sight nor a refusal busy -> test=python/honest-mutation/conformance/probe_advance_schedule_unseen_stays_busy.py::probe_advance_schedule_unseen_stays_busy
# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_schedule -> feature=specs/features/honest-mutation.feature::advance_schedule records the parent's diagnostic for a failed channel with a result -> test=python/honest-mutation/conformance/probe_advance_schedule_failed_channel_reason.py::probe_advance_schedule_failed_channel_reason
# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_schedule -> feature=specs/features/honest-mutation.feature::advance_schedule copies the law of a delivered message -> test=python/honest-mutation/conformance/probe_advance_schedule_copies_the_law.py::probe_advance_schedule_copies_the_law
# hd: advance_schedule
def advance_schedule(schedule, sights, refused, now, bounds):
    pending = list(schedule["pending"])
    idle = list(schedule["idle"])
    busy = dict(schedule["busy"])
    outcomes = dict(schedule["outcomes"])
    reasons = dict(schedule["reasons"])
    laws = dict(schedule["laws"])
    actions = []
    # A refused send is a failed channel, so a refused worker is judged although nothing looked at it.
    seen = {sight["worker"] for sight in sights}
    unseen = [{"worker": number, "alive": True, "has_result": False, "channel_failed": True, "message": None, "resident_bytes": None} for number in filter(lambda number: number in busy and number not in seen, refused)]
    for sight in [*sights, *unseen]:
        worker = sight["worker"]
        held = busy[worker]
        position = held["job"]["position"]
        resident = sight["resident_bytes"]
        judged = parent_outcome(
            sight["has_result"],
            sight["alive"],
            sight["channel_failed"] or worker in refused,
            resident is not None and resident > bounds["memory_bytes"],
            now - held["since"] > bounds["deadline_seconds"],
        )
        match (judged, sight["has_result"]):
            case (None, False):
                continue
            case (None, True):
                message = sight["message"]
                outcomes[position] = suite_outcome(message["ending"], message["errno"])
                match message["reason"]:
                    case None:
                        pass
                    case reason:
                        reasons[position] = reason
                match message["law"]:
                    case None:
                        pass
                    case law:
                        laws[position] = law
                disposal = ()
            case _:
                outcomes[position] = judged
                reasons[position] = {
                    "time_bound": f"killed at the {bounds['deadline_seconds']}s deadline",
                    "memory_bound": "killed at the worker memory ceiling",
                    "harness_fault": "the worker or its channel failed",
                }[judged["cause"]]
                disposal = ({"kind": "kill", "worker": worker, "job": None},)
        del busy[worker]
        # A process holds one job, so every judged worker's process is disposed of.
        actions.extend((*disposal, {"kind": "reap", "worker": worker, "job": held["job"]}))
        match len(pending) > len(idle):
            case True:
                actions.append({"kind": "spawn", "worker": worker, "job": None})
                idle.append(worker)
    while idle and pending:
        worker, job = idle.pop(0), pending.pop(0)
        busy[worker] = {"job": job, "since": now}
        actions.append({"kind": "send", "worker": worker, "job": job})
    return {"pending": pending, "idle": idle, "busy": busy, "outcomes": outcomes, "reasons": reasons, "laws": laws, "actions": actions, "done": not pending and not busy}


# inherits: hd=python/honest-mutation/honest-mutation.hd::apply_reaps -> feature=specs/features/honest-mutation.feature::apply_reaps handles a judged and an unjudged failed cleanup together -> test=python/honest-mutation/conformance/probe_apply_reaps_both_kinds.py::probe_apply_reaps_both_kinds
# inherits: hd=python/honest-mutation/honest-mutation.hd::apply_reaps -> feature=specs/features/honest-mutation.feature::apply_reaps turns a judged change whose cleanup failed into a harness fault -> test=python/honest-mutation/conformance/probe_apply_reaps_judged_change.py::probe_apply_reaps_judged_change
# inherits: hd=python/honest-mutation/honest-mutation.hd::apply_reaps -> feature=specs/features/honest-mutation.feature::apply_reaps changes nothing when no cleanup failed -> test=python/honest-mutation/conformance/probe_apply_reaps_no_failure.py::probe_apply_reaps_no_failure
# inherits: hd=python/honest-mutation/honest-mutation.hd::apply_reaps -> feature=specs/features/honest-mutation.feature::apply_reaps applies a failed cleanup to the unchanged source at position -1 -> test=python/honest-mutation/conformance/probe_apply_reaps_unchanged_source.py::probe_apply_reaps_unchanged_source
# inherits: hd=python/honest-mutation/honest-mutation.hd::apply_reaps -> feature=specs/features/honest-mutation.feature::apply_reaps stops the run for a failed cleanup with no judged change -> test=python/honest-mutation/conformance/probe_apply_reaps_unjudged_stops.py::probe_apply_reaps_unjudged_stops
# hd: apply_reaps
def apply_reaps(outcomes, reasons, failed):
    judged = dict(outcomes)
    said = dict(reasons)
    stopped = None
    for action in failed:
        match action["job"]:
            case None:
                stopped = "harness_fault"
            case {"position": position}:
                judged[position] = suite_outcome("cleanup_failed", None)
                said[position] = "the worker cleanup failed"
    return {"outcomes": judged, "reasons": said, "stopped": stopped}


# inherits: hd=python/honest-mutation/honest-mutation.hd::tally_gate -> feature=specs/features/honest-mutation.feature::tally_gate passes equal unlocated candidates that were all caught -> test=python/honest-mutation/conformance/probe_tally_gate_equal_unlocated.py::probe_tally_gate_equal_unlocated
# inherits: hd=python/honest-mutation/honest-mutation.hd::tally_gate -> feature=specs/features/honest-mutation.feature::tally_gate passes a run whose only misses are excused -> test=python/honest-mutation/conformance/probe_tally_gate_excused_only.py::probe_tally_gate_excused_only
# inherits: hd=python/honest-mutation/honest-mutation.hd::tally_gate -> feature=specs/features/honest-mutation.feature::tally_gate fails a baseline that did not survive even with no candidates -> test=python/honest-mutation/conformance/probe_tally_gate_failed_baseline.py::probe_tally_gate_failed_baseline
# inherits: hd=python/honest-mutation/honest-mutation.hd::tally_gate -> feature=specs/features/honest-mutation.feature::tally_gate fails the gate for each unexcused or unplaced condition -> test=python/honest-mutation/conformance/probe_tally_gate_failing_conditions.py::probe_tally_gate_failing_conditions
# inherits: hd=python/honest-mutation/honest-mutation.hd::tally_gate -> feature=specs/features/honest-mutation.feature::tally_gate writes each listed change as its kind and label -> test=python/honest-mutation/conformance/probe_tally_gate_line_format.py::probe_tally_gate_line_format
# inherits: hd=python/honest-mutation/honest-mutation.hd::tally_gate -> feature=specs/features/honest-mutation.feature::tally_gate fails a change that can run and has no outcome -> test=python/honest-mutation/conformance/probe_tally_gate_missing_outcome.py::probe_tally_gate_missing_outcome
# inherits: hd=python/honest-mutation/honest-mutation.hd::tally_gate -> feature=specs/features/honest-mutation.feature::tally_gate counts a no_change candidate neither in total nor as unspliced -> test=python/honest-mutation/conformance/probe_tally_gate_no_change.py::probe_tally_gate_no_change
# inherits: hd=python/honest-mutation/honest-mutation.hd::tally_gate -> feature=specs/features/honest-mutation.feature::tally_gate fails a repeated located identity although every change was caught -> test=python/honest-mutation/conformance/probe_tally_gate_repeated_caught.py::probe_tally_gate_repeated_caught
# inherits: hd=python/honest-mutation/honest-mutation.hd::tally_gate -> feature=specs/features/honest-mutation.feature::tally_gate lets no declaration excuse a repeated identity -> test=python/honest-mutation/conformance/probe_tally_gate_repeated_declared.py::probe_tally_gate_repeated_declared
# inherits: hd=python/honest-mutation/honest-mutation.hd::tally_gate -> feature=specs/features/honest-mutation.feature::tally_gate sets aside only what the declaration excuses -> test=python/honest-mutation/conformance/probe_tally_gate_set_aside.py::probe_tally_gate_set_aside
# inherits: hd=python/honest-mutation/honest-mutation.hd::tally_gate -> feature=specs/features/honest-mutation.feature::tally_gate fails a stopped run that no declaration excuses -> test=python/honest-mutation/conformance/probe_tally_gate_stopped.py::probe_tally_gate_stopped
# hd: tally_gate
def tally_gate(inventory, outcomes, baseline, declared, stopped):
    match declared:
        case None:
            approved = {}
        case record:
            approved = record
    total, caught, set_aside, unrun = 0, 0, 0, 0
    undeclared, undecided, unspliced = [], [], []
    for position, candidate in enumerate(inventory["candidates"]):
        line = f"{candidate['change_kind']}  {candidate['label']}"
        match candidate["splice"]:
            case None:
                total += 1
            case {"cause": "no_change"}:
                continue
            case _:
                unspliced.append(line)
                continue
        match outcomes.get(position):
            case None:
                unrun += 1  # a change nothing judged never passes the gate
            case {"observation": "caught"}:
                caught += 1
            case outcome:
                match (outcome["observation"], excuses(outcome, candidate["label"] in approved)):
                    case ("survived", True):
                        set_aside += 1
                    case ("survived", False):
                        undeclared.append(line)
                    case ("undecided", excused):
                        undecided.append({"position": position, "line": line, "excused": excused})
    failed = (
        baseline["observation"] != "survived"
        or bool(undeclared or unspliced or unrun or inventory["unparsed"])
        or not all(entry["excused"] for entry in undecided)
        or declared is None
        or stopped is not None
        or repeats_located(inventory["candidates"])
    )
    return {"total": total, "caught": caught, "set_aside": set_aside, "undeclared": undeclared, "undecided": undecided, "unspliced": unspliced, "gate_status": int(failed)}


# inherits: hd=python/honest-mutation/honest-mutation.hd::build_capture -> feature=specs/features/honest-mutation.feature::build_capture lists the whole inventory even when the unchanged source did not pass -> test=python/honest-mutation/conformance/probe_build_capture_failed_baseline.py::probe_build_capture_failed_baseline
# inherits: hd=python/honest-mutation/honest-mutation.hd::build_capture -> feature=specs/features/honest-mutation.feature::build_capture passes an explicit stop to the capture unchanged -> test=python/honest-mutation/conformance/probe_build_capture_stopped.py::probe_build_capture_stopped
# inherits: hd=python/honest-mutation/honest-mutation.hd::build_capture -> feature=specs/features/honest-mutation.feature::build_capture passes the laws to the capture -> test=python/honest-mutation/conformance/probe_build_capture_passes_the_laws.py::probe_build_capture_passes_the_laws
# hd: build_capture
def build_capture(inventory, outcomes, laws, baseline, gate_status, stopped):
    return capture_run(baseline_outcome(baseline), inventory["candidates"], outcomes, laws, inventory["unparsed"], gate_status, stopped)


# inherits: hd=python/honest-mutation/honest-mutation.hd::print_replication_refusal -> feature=specs/features/honest-mutation.feature::print_replication_refusal writes the unparsed lines and the cause -> test=python/honest-mutation/conformance/probe_print_replication_refusal.py::probe_print_replication_refusal
# hd: print_replication_refusal
def print_replication_refusal(module, unparsed, fault):
    name = f"mutate: honest-{module} —"
    lines = [f"{name} {unit} did not parse, no mutants" for unit in unparsed]
    lines.append(f"{name} refused before any database work. {fault['code']}: {fault['advice']}. No suite of this module ran.")
    text = "".join(f"{line}\n" for line in lines)
    match sys.stderr:
        case None:
            pass
        case target:
            try:
                target.flush()
                try:
                    descriptor = target.fileno()
                except io.UnsupportedOperation:
                    target.write(text)
                    target.flush()
                else:
                    remaining = memoryview(text.encode(target.encoding, target.errors))
                    while remaining:
                        remaining = remaining[os.write(descriptor, remaining):]
            except (OSError, ValueError):
                pass


# inherits: hd=python/honest-mutation/honest-mutation.hd::print_module -> feature=specs/features/honest-mutation.feature::print_module attempts later messages after one is lost on the same stream -> test=python/honest-mutation/conformance/probe_print_module_later_messages.py::probe_print_module_later_messages
# inherits: hd=python/honest-mutation/honest-mutation.hd::print_module -> feature=specs/features/honest-mutation.feature::print_module delivers every message of the working stream when the other fails -> test=python/honest-mutation/conformance/probe_print_module_other_stream_fails.py::probe_print_module_other_stream_fails
# inherits: hd=python/honest-mutation/honest-mutation.hd::print_module -> feature=specs/features/honest-mutation.feature::print_module adds one line for each unparsed unit after a passing baseline -> test=python/honest-mutation/conformance/probe_print_module_unparsed_passing.py::probe_print_module_unparsed_passing
# inherits: hd=python/honest-mutation/honest-mutation.hd::print_module -> feature=specs/features/honest-mutation.feature::print_module prints only the host's line for a baseline that did not survive -> test=python/honest-mutation/conformance/probe_print_module_unparsed_failed_baseline.py::probe_print_module_unparsed_failed_baseline
# inherits: hd=python/honest-mutation/honest-mutation.hd::print_module -> feature=specs/features/honest-mutation.feature::print_module writes the cleanup line after the unparsed lines and the baseline's lines -> test=python/honest-mutation/conformance/probe_print_module_cleanup_last.py::probe_print_module_cleanup_last
# inherits: hd=python/honest-mutation/honest-mutation.hd::print_module -> feature=specs/features/honest-mutation.feature::print_module says on stderr that a worker cleanup failed when the run was stopped -> test=python/honest-mutation/conformance/probe_print_module_says_a_worker_cleanup_failed.py::probe_print_module_says_a_worker_cleanup_failed
# inherits: hd=python/honest-mutation/honest-mutation.hd::print_module -> feature=specs/features/honest-mutation.feature::print_module prints the host's present lines for a passing baseline -> test=python/honest-mutation/conformance/probe_print_module_prints_the_present_lines_for_a_passing_baseline.py::probe_print_module_prints_the_present_lines_for_a_passing_baseline
# hd: print_module
def print_module(module, baseline, tally, inventory, reasons, stopped):
    name = f"mutate: honest-{module} —"
    messages = [("stderr", f"{name} {unit} did not parse, no mutants") for unit in inventory["unparsed"]]
    match baseline["observation"]:
        case "undecided":
            messages += [("stderr", f"{name} the unmutated source is UNDECIDED ({reasons[-1]}). Every mutant would be judged by the clock rather than by the suite, so no verdict in this run would mean anything. Raise the bound, or make the suite finish inside it.")]
        case "caught":
            messages += [("stderr", f"{name} the conformance suite does not pass on the unmutated source; adequacy is undefined until it is green (fix the suite first).")]
        case "survived":
            messages.append(("stdout", f"{name} {tally['caught']} caught, {tally['set_aside']} set aside, {len(tally['undeclared'])} undeclared, {len(tally['undecided'])} undecided of {tally['total']} mutants"))
            match inventory:
                case {"jobs": jobs, "candidates": candidates}:
                    raw = sum(candidate["splice"] is None for candidate in candidates)
                    match raw != len(jobs):
                        case True:
                            messages.append(("stdout", f"{name} {raw} runnable candidate labels, {len(jobs)} unique scheduled edits"))
            messages.extend(("stdout", f"  SURVIVED  {line}") for line in tally["undeclared"])
            for entry in tally["undecided"]:
                standing = {True: "declared", False: "UNDECLARED — this is what fails the gate"}[entry["excused"]]
                messages.append(("stdout", f"  UNDECIDED {entry['line']}\n              {reasons[entry['position']]}; {standing}"))
            match tally["unspliced"]:
                case [_, *_] as missed:
                    messages.append(("stderr", f"{name} {len(missed)} of {tally['total'] + len(missed)} mutants could not be spliced into the source. mutate_source generated them but the harness could not place them, so the generated byte range and original source disagree — a harness fault, not a suite fault. The gate cannot measure what it cannot splice, so this is a hard failure."))
                    messages.extend(("stderr", f"  UNSPLICED {line}") for line in missed)
    match stopped:
        case None:
            pass
        case _:
            messages.append(("stderr", f"{name} a worker cleanup failed, so the gate does not pass."))
    streams = {"stdout": sys.stdout, "stderr": sys.stderr}
    for stream, message in messages:
        line = message + "\n"
        match streams[stream]:
            case None:
                pass
            case target:
                try:
                    target.flush()
                    try:
                        descriptor = target.fileno()
                    except io.UnsupportedOperation:
                        target.write(line)
                        target.flush()
                    else:
                        remaining = memoryview(line.encode(target.encoding, target.errors))
                        while remaining:
                            remaining = remaining[os.write(descriptor, remaining):]
                except (OSError, ValueError):
                    pass


# inherits: hd=python/honest-mutation/honest-mutation.hd::print_closing -> feature=specs/features/honest-mutation.feature::print_closing loses the closing line without moving it to the other stream -> test=python/honest-mutation/conformance/probe_print_closing_lost.py::probe_print_closing_lost
# inherits: hd=python/honest-mutation/honest-mutation.hd::print_closing -> feature=specs/features/honest-mutation.feature::print_closing writes the all-caught line to stdout for gate status 0 -> test=python/honest-mutation/conformance/probe_print_closing_writes_the_all_caught_line.py::probe_print_closing_writes_the_all_caught_line
# inherits: hd=python/honest-mutation/honest-mutation.hd::print_closing -> feature=specs/features/honest-mutation.feature::print_closing writes the advice to stderr for a nonzero gate status -> test=python/honest-mutation/conformance/probe_print_closing_writes_the_advice_to_stderr.py::probe_print_closing_writes_the_advice_to_stderr
# hd: print_closing
def print_closing(gate_status):
    match gate_status:
        case 0:
            stream, line = sys.stdout, "mutate: every mutant is caught or declared equivalent — the suite is mutation-adequate.\n"
        case _:
            stream, line = sys.stderr, "mutate: add a conformance case that catches each survivor above, or declare it equivalent with a reason in conformance/mutants_setaside.json. An UNDECIDED mutant is not a survivor and not a catch: its run never finished, so nothing judged it. Give it room to finish, or declare it non-terminating with that reason once someone has looked.\n"
    match stream:
        case None:
            pass
        case target:
            try:
                target.flush()
                try:
                    descriptor = target.fileno()
                except io.UnsupportedOperation:
                    target.write(line)
                    target.flush()
                else:
                    remaining = memoryview(line.encode(target.encoding, target.errors))
                    while remaining:
                        remaining = remaining[os.write(descriptor, remaining):]
            except (OSError, ValueError):
                pass
