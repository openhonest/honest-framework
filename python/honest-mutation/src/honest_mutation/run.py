"""Run the mutation gate and keep its launcher and worker entry points available."""

import contextlib
import ctypes
import ctypes.util
import functools
import importlib.abc
import importlib.machinery
import importlib.util
import io
import json
import multiprocessing
import multiprocessing.connection
import os
import pathlib
import re
import secrets
import signal
import subprocess
import sys
import tempfile
import time
import types
import urllib.parse
from honest_test import mutate_source
from .capture import repeats_located
from .report import finish_report
from .report import open_report
from .fixture_lifecycle import (
    abandon_cluster_start,
    abandon_fixture_prepare,
    advance_cluster_start,
    advance_cluster_stop,
    advance_fixture_prepare,
    advance_fixture_remove,
    append_config,
    base_answer,
    begin_cluster_start,
    begin_cluster_stop,
    begin_fixture_prepare,
    begin_fixture_remove,
    delete_recorded,
    effect_answer,
    job_removal_verdict,
    job_tokens,
    make_base,
    make_job_directory,
    make_run_directories,
    own_run,
    print_retained,
    read_base,
    read_binaries,
    read_identity,
    read_job,
    read_parent,
    read_run,
    read_server_processes,
    read_server_status,
    read_started,
    read_token,
    removal_verdict,
    remove_job_directory,
    remove_password_file,
    remove_run,
    run_base,
    run_cluster_revoke,
    run_facts,
    run_initdb,
    run_job_statement,
    run_located,
    search_places,
    start_server,
    status_answer,
    stop_server,
    write_owner_record,
    write_password_file,
)
from .schedule_results import (
    addresses_admitted,
    advance_schedule,
    apply_reaps,
    bind_addresses,
    build_capture,
    build_inventory,
    close_run,
    only_repeat_fails,
    print_closing,
    print_module,
    print_record_fault,
    print_repeat,
    print_replication_refusal,
    share_results,
    start_schedule,
    tally_gate,
)
from .worker import (
    CONTROLLER_PREFIX,
    JOB_TREE_PREFIX,
    LEASE_SECONDS,
    SuiteAlarm,
    claim_directory,
    controller_copy,
    decide_stale,
    drop_targets,
    fcntl,
    hold_lock,
    make_job_tree,
    prepare_worker,
    process_start,
    read_claims,
    read_law,
    read_owner,
    read_replication_laws,
    read_wall_time,
    receive_job,
    remove_job_tree,
    run_suite,
    run_worker,
    send_message,
    serve_jobs,
    sweep_stale,
    worker_message,
)


# inherits: hd=python/honest-mutation/honest-mutation.hd::run_report -> feature=specs/features/honest-mutation.feature::run_report is entered for every invocation of the host -> test=python/honest-mutation/conformance/probe_run_report_every_invocation.py::probe_run_report_every_invocation
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_report -> feature=specs/features/honest-mutation.feature::run_report returns 3 for an invalid request without a session ending -> test=python/honest-mutation/conformance/probe_run_report_invalid.py::probe_run_report_invalid
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_report -> feature=specs/features/honest-mutation.feature::run_report returns the status the session ending gives -> test=python/honest-mutation/conformance/probe_run_report_status.py::probe_run_report_status
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_report -> feature=specs/features/honest-mutation.feature::run_report returns the gate status of a run without the report option -> test=python/honest-mutation/conformance/probe_run_report_without_option.py::probe_run_report_without_option
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_report -> feature=specs/features/honest-mutation.feature::run_report hands PATH to schedule_report as search_path -> test=python/honest-mutation/conformance/probe_run_report_hands_path_to_schedule_report_as_search.py::probe_run_report_hands_path_to_schedule_report_as_search
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_report -> feature=specs/features/honest-mutation.feature::run_report hands the literal /tmp to schedule_report as run_parent -> test=python/honest-mutation/conformance/probe_run_report_hands_the_literal_tmp.py::probe_run_report_hands_the_literal_tmp
# hd: run_report
def run_report(argv, root, bounds, workers):
    return schedule_report(argv, root, bounds, workers, os.environ.get("PATH"), os.environ.get("HONEST_SYNC_SERVER"), "/tmp")


# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report keeps the exit status when a stream is absent at start -> test=python/honest-mutation/conformance/probe_schedule_report_absent_stream.py::probe_schedule_report_absent_stream
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report makes every later print call and ends the session when delivery fails -> test=python/honest-mutation/conformance/probe_schedule_report_broken_every_call.py::probe_schedule_report_broken_every_call
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report keeps the gate status through process exit with broken output pipes -> test=python/honest-mutation/conformance/probe_schedule_report_broken_gate_status.py::probe_schedule_report_broken_gate_status
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report judges the next module after output is lost -> test=python/honest-mutation/conformance/probe_schedule_report_broken_next_module.py::probe_schedule_report_broken_next_module
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report publishes the report and keeps the gate status with broken output pipes -> test=python/honest-mutation/conformance/probe_schedule_report_broken_publishes.py::probe_schedule_report_broken_publishes
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report exits 3 for an invalid request with a broken stderr pipe -> test=python/honest-mutation/conformance/probe_schedule_report_broken_refusal.py::probe_schedule_report_broken_refusal
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report starts workers after a lost stderr message -> test=python/honest-mutation/conformance/probe_schedule_report_broken_then_spawns.py::probe_schedule_report_broken_then_spawns
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report exits 3 when the report write fails and stderr is broken -> test=python/honest-mutation/conformance/probe_schedule_report_broken_unwritable.py::probe_schedule_report_broken_unwritable
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report gives the deadline reason for an unchanged source the parent stopped -> test=python/honest-mutation/conformance/probe_schedule_report_deadline_reason.py::probe_schedule_report_deadline_reason
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report hands a failed reap listed by a Schedule to apply_reaps with its job -> test=python/honest-mutation/conformance/probe_schedule_report_failed_reap.py::probe_schedule_report_failed_reap
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report runs the suite and states the verdict when a valid request has an input fault -> test=python/honest-mutation/conformance/probe_schedule_report_input_fault.py::probe_schedule_report_input_fault
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report starts no cluster for selectors that do not need PostgreSQL -> test=python/honest-mutation/conformance/probe_schedule_report_no_cluster.py::probe_schedule_report_no_cluster
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report runs no job for a selector with no source -> test=python/honest-mutation/conformance/probe_schedule_report_no_source.py::probe_schedule_report_no_source
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report runs each job in its own process with no more than workers live -> test=python/honest-mutation/conformance/probe_schedule_report_own_process.py::probe_schedule_report_own_process
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report prints the record diagnostic for a malformed or unreadable record in both report modes -> test=python/honest-mutation/conformance/probe_schedule_report_record_bad.py::probe_schedule_report_record_bad
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report prints the record diagnostic once for each module with a bad record -> test=python/honest-mutation/conformance/probe_schedule_report_record_each_module.py::probe_schedule_report_record_each_module
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report prints no record diagnostic for an absent or well formed record -> test=python/honest-mutation/conformance/probe_schedule_report_record_good.py::probe_schedule_report_record_good
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report keeps the record diagnostic when the report cannot be written -> test=python/honest-mutation/conformance/probe_schedule_report_record_unwritable.py::probe_schedule_report_record_unwritable
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report prints the record diagnostic whatever else the run observes -> test=python/honest-mutation/conformance/probe_schedule_report_record_whatever.py::probe_schedule_report_record_whatever
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report refuses an invalid request before any suite -> test=python/honest-mutation/conformance/probe_schedule_report_refusal.py::probe_schedule_report_refusal
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report judges each selector of a run without the report option -> test=python/honest-mutation/conformance/probe_schedule_report_selectors.py::probe_schedule_report_selectors
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report hands each spawn the root, module, worker number and bounds -> test=python/honest-mutation/conformance/probe_schedule_report_spawn_arguments.py::probe_schedule_report_spawn_arguments
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report splits each selector at its first colon -> test=python/honest-mutation/conformance/probe_schedule_report_split.py::probe_schedule_report_split
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report keeps the printed gate line when the report cannot be written -> test=python/honest-mutation/conformance/probe_schedule_report_unwritable.py::probe_schedule_report_unwritable
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report makes a job whose process did not start a harness fault and removes its fixture -> test=python/honest-mutation/conformance/probe_schedule_report_start_failed.py::probe_schedule_report_start_failed
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report abandons an unfinished unit when an exception leaves it -> test=python/honest-mutation/conformance/probe_schedule_report_abandons_unfinished_unit.py::probe_schedule_report_abandons_unfinished_unit
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report catches signals once before the first cluster or process and releases them last -> test=python/honest-mutation/conformance/probe_schedule_report_catch_release.py::probe_schedule_report_catch_release
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report draws new tokens before each fixture preparation -> test=python/honest-mutation/conformance/probe_schedule_report_draws_new_tokens.py::probe_schedule_report_draws_new_tokens
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report removes fixtures and stops the cluster when it leaves by an exception -> test=python/honest-mutation/conformance/probe_schedule_report_exception.py::probe_schedule_report_exception
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report prepares a fixture for each spawn and removes it after the process is reaped -> test=python/honest-mutation/conformance/probe_schedule_report_fixture_per_spawn.py::probe_schedule_report_fixture_per_spawn
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report keeps credentials out of argv, diagnostics and reports -> test=python/honest-mutation/conformance/probe_schedule_report_keeps_credentials_out.py::probe_schedule_report_keeps_credentials_out
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report does not repeat a finished removal or stop -> test=python/honest-mutation/conformance/probe_schedule_report_no_repeat_finished.py::probe_schedule_report_no_repeat_finished
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report starts one cluster for the run and stops it after the last selector that needs it -> test=python/honest-mutation/conformance/probe_schedule_report_one_cluster.py::probe_schedule_report_one_cluster
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report performs one effect for each step a cluster planner asks -> test=python/honest-mutation/conformance/probe_schedule_report_performs_cluster_steps.py::probe_schedule_report_performs_cluster_steps
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report performs one effect for each step a fixture planner asks -> test=python/honest-mutation/conformance/probe_schedule_report_performs_fixture_steps.py::probe_schedule_report_performs_fixture_steps
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report pulls the run facts once before the cluster start -> test=python/honest-mutation/conformance/probe_schedule_report_pulls_facts_once.py::probe_schedule_report_pulls_facts_once
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report raises for a step outside its match -> test=python/honest-mutation/conformance/probe_schedule_report_raises_outside_match.py::probe_schedule_report_raises_outside_match
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report makes a failed fixture removal the fault of the job that held it -> test=python/honest-mutation/conformance/probe_schedule_report_removal_failed.py::probe_schedule_report_removal_failed
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report names the retained paths when a stopped cluster cannot be removed -> test=python/honest-mutation/conformance/probe_schedule_report_retained_after_remove_fails.py::probe_schedule_report_retained_after_remove_fails
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report names the retained paths before a signal or an exception leaves -> test=python/honest-mutation/conformance/probe_schedule_report_retained_before_leaving.py::probe_schedule_report_retained_before_leaving
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report keeps the failure and the records when the retained line cannot be delivered -> test=python/honest-mutation/conformance/probe_schedule_report_retained_undelivered.py::probe_schedule_report_retained_undelivered
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report judges a job whose setup failed as a harness fault without running its suite -> test=python/honest-mutation/conformance/probe_schedule_report_setup_failed.py::probe_schedule_report_setup_failed
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report leaves identifiable remains after SIGKILL -> test=python/honest-mutation/conformance/probe_schedule_report_sigkill.py::probe_schedule_report_sigkill
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report keeps a completed report for a signal after the publication cutoff -> test=python/honest-mutation/conformance/probe_schedule_report_signal_after_cutoff.py::probe_schedule_report_signal_after_cutoff
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report publishes nothing for a signal read at the publication cutoff -> test=python/honest-mutation/conformance/probe_schedule_report_signal_at_cutoff.py::probe_schedule_report_signal_at_cutoff
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report runs a begun removal or stop unit to its end after a signal -> test=python/honest-mutation/conformance/probe_schedule_report_signal_begun_unit.py::probe_schedule_report_signal_begun_unit
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report starts nothing more after a supported signal at each checkpoint -> test=python/honest-mutation/conformance/probe_schedule_report_signal_checkpoints.py::probe_schedule_report_signal_checkpoints
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report attempts every cleanup after a signal whatever an earlier one answered -> test=python/honest-mutation/conformance/probe_schedule_report_signal_cleanup_all.py::probe_schedule_report_signal_cleanup_all
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report cleans up in dependency order after a signal inside a preparation -> test=python/honest-mutation/conformance/probe_schedule_report_signal_dependency_order.py::probe_schedule_report_signal_dependency_order
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report acts on a signal that arrives during a command when the command returns -> test=python/honest-mutation/conformance/probe_schedule_report_signal_during_command.py::probe_schedule_report_signal_during_command
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report returns 128 plus the signal when the restored handler returns -> test=python/honest-mutation/conformance/probe_schedule_report_signal_handler_returns.py::probe_schedule_report_signal_handler_returns
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report gives no verdict and ends no session after a supported signal -> test=python/honest-mutation/conformance/probe_schedule_report_signal_no_verdict.py::probe_schedule_report_signal_no_verdict
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report finishes cleanup when a second signal arrives during it -> test=python/honest-mutation/conformance/probe_schedule_report_signal_second.py::probe_schedule_report_signal_second
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report lets an exception leave unchanged when a signal was recorded -> test=python/honest-mutation/conformance/probe_schedule_report_signal_then_exception.py::probe_schedule_report_signal_then_exception
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report keeps the evidence of a failed ordinary cluster stop -> test=python/honest-mutation/conformance/probe_schedule_report_stop_failed.py::probe_schedule_report_stop_failed
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report keeps every run file under the run parent it is handed -> test=python/honest-mutation/conformance/probe_schedule_report_routes_to_the_test_parent.py::probe_schedule_report_routes_to_the_test_parent
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report starts no server under an unverified parent or a wrong base -> test=python/honest-mutation/conformance/probe_schedule_report_refuses_parent_and_base.py::probe_schedule_report_refuses_parent_and_base
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report builds the whole inventory before it runs the unchanged source -> test=python/honest-mutation/conformance/probe_schedule_report_builds_the_inventory_before_the_unchanged_source.py::probe_schedule_report_builds_the_inventory_before_the_unchanged_source
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report runs no other job when the unchanged source does not survive -> test=python/honest-mutation/conformance/probe_schedule_report_runs_no_other_job_when_the_unchanged_source_fails.py::probe_schedule_report_runs_no_other_job_when_the_unchanged_source_fails
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report performs the listed actions in order and reaps every spawned worker -> test=python/honest-mutation/conformance/probe_schedule_report_performs_the_listed_actions_and_reaps_every_worker.py::probe_schedule_report_performs_the_listed_actions_and_reaps_every_worker
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report hands the supplied worker count to start_schedule unchanged -> test=python/honest-mutation/conformance/probe_schedule_report_hands_the_worker_count_to_start_schedule.py::probe_schedule_report_hands_the_worker_count_to_start_schedule
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report reports a cleanup fault on a judged change as that change and not as a stopped run -> test=python/honest-mutation/conformance/probe_schedule_report_reports_a_cleanup_fault_as_that_change.py::probe_schedule_report_reports_a_cleanup_fault_as_that_change
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report prints the closing line once after the module and before the session ends -> test=python/honest-mutation/conformance/probe_schedule_report_prints_the_closing_line_once.py::probe_schedule_report_prints_the_closing_line_once
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report prints no repeat diagnostic for a module without a repeated identity -> test=python/honest-mutation/conformance/probe_schedule_report_prints_no_repeat_diagnostic_without_a_repeated_identity.py::probe_schedule_report_prints_no_repeat_diagnostic_without_a_repeated_identity
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report prints the closing advice once for a run with a survivor -> test=python/honest-mutation/conformance/probe_schedule_report_prints_the_closing_advice_once_for_a_survivor.py::probe_schedule_report_prints_the_closing_advice_once_for_a_survivor
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report dispatches one job for two verified labels and records both observations -> test=python/honest-mutation/conformance/probe_schedule_report_shared_edits.py::probe_schedule_report_shared_edits
# hd: schedule_report
def schedule_report(argv, root, bounds, workers, search_path, server_program, run_parent):
    session = open_session(argv, root, bounds)
    match session["request"]["fault"]:
        case None:
            pass
        case fault:
            print_refusal(fault)
            return 3
    selectors = session["request"]["selectors"]
    last_postgres = max(filter(lambda index: needs_postgres(selectors[index].partition(":")[0]), range(len(selectors))), default=None)
    status, halted, repeat_only = None, False, []
    # What is held and must be undone on every way out.
    live, fixtures, held, cluster, starting, preparing, facts, tried = {}, {}, {}, None, None, None, None, False
    loaded = None
    trap = catch_signals()
    # A unit step with no arm leaves answer as None, and its advance function raises on it.
    try:
        try:
            for index, selector in enumerate(selectors):
                halted = read_signal(trap) is not None
                match halted:
                    case True:
                        break
                module, _, only = selector.partition(":")
                sources = read_sources(root, module, only or None)
                parsed = read_changes(sources)
                match parsed:
                    case {"unit": unit, "refusal": refusal}:
                        print_refusal(parsed)
                        return end_session(session, {
                            "baseline": None, "changes": [], "gate_status": 1,
                            "stopped": refusal["numeric_cause"], "unparsed": [unit],
                        })
                inventory = build_inventory(sources, parsed)
                declared = read_set_aside(root, module)
                match declared:
                    case None:
                        print_record_fault(module)
                baseline = {"observation": "survived", "cause": None}
                outcomes, reasons, laws, stopped = {}, {}, {}, None
                # preflighted is None until this module's one preflight has run.
                read = read_replication_laws(root, module)
                listed, preflighted, refusal = required_laws(module, read), None, None
                unchanged = [{"position": -1, "fqmn": source["fqmn"], "path": source["path"], "source": source["text"]} for source in sources[:1]]
                for phase, jobs in (("unchanged", unchanged), ("changes", inventory["jobs"])):
                    match (phase, baseline["observation"]):
                        case ("changes", "caught" | "undecided"):
                            break
                    schedule = start_schedule(jobs, workers)
                    failed = []
                    while True:
                        refused = []
                        for action in schedule["actions"]:
                            number = action["worker"]
                            match action["kind"]:
                                case "spawn":
                                    halted = read_signal(trap) is not None
                                    match halted:
                                        case True:
                                            break
                                    # A module with replication laws is admitted or refused here, before any database work for it.
                                    refusal = refusal or law_fault(read, listed, needs_postgres(module))
                                    match (refusal, listed, preflighted):
                                        case (None, [_, *_], None):
                                            halted = read_signal(trap) is not None
                                            match halted:
                                                case True:
                                                    break
                                            loaded = load_fixture(root, module)
                                            match loaded["fault"]:
                                                case None:
                                                    refusal = run_preflight(loaded["fixture"], server_program, search_path)
                                                case fault:
                                                    refusal = fault
                                            preflighted = refusal is None
                                    match refusal:
                                        case None:
                                            pass
                                        case _:
                                            continue  # the slot gets no process, so its send is refused
                                    match (needs_postgres(module), tried):
                                        case (True, False):
                                            tried = True
                                            identity = read_identity()
                                            binaries = read_binaries(search_places(search_path))
                                            run_token, admin_password = read_token(4), read_token(16)
                                            match binaries:
                                                case []:
                                                    started = None
                                                case _:
                                                    started = read_started(identity["pid"])
                                            base = run_base(run_parent, read_parent(run_parent), identity["uid"])
                                            facts = run_facts(identity, base, binaries, run_token, admin_password, started)
                                            halted = read_signal(trap) is not None
                                            match halted:
                                                case True:
                                                    break
                                            starting = begin_cluster_start(facts)
                                            while starting["step"] is not None:
                                                answer = None
                                                match starting["step"]:
                                                    case "make_base":
                                                        answer = effect_answer(make_base(facts["base"]))
                                                    case "read_base":
                                                        answer = base_answer(read_base(facts["base"]))
                                                    case "write_owner_record":
                                                        answer = effect_answer(write_owner_record(starting["cluster"], facts["identity"]["pid"], facts["started"]))
                                                    case "make_run_directories":
                                                        answer = effect_answer(make_run_directories(starting["cluster"]))
                                                    case "write_password_file":
                                                        answer = effect_answer(write_password_file(starting["cluster"]))
                                                    case "run_initdb":
                                                        answer = effect_answer(run_initdb(starting["cluster"]))
                                                    case "remove_password_file":
                                                        answer = effect_answer(remove_password_file(starting["cluster"]))
                                                    case "append_config":
                                                        answer = effect_answer(append_config(starting["cluster"], workers))
                                                    case "start_server":
                                                        answer = effect_answer(start_server(starting["cluster"]))
                                                    case "revoke_connect":
                                                        answer = effect_answer(run_cluster_revoke(starting["cluster"], starting["catalog"]))
                                                    case "stop_server":
                                                        answer = effect_answer(stop_server(starting["cluster"]))
                                                    case "read_server_status":
                                                        answer = status_answer(read_server_status(starting["cluster"]))
                                                    case "read_server_processes":
                                                        answer = status_answer(read_server_processes(starting["cluster"]))
                                                    case "remove_run":
                                                        answer = effect_answer(remove_run(starting["cluster"]))
                                                    case "print_retained":
                                                        print_retained(starting["cluster"])
                                                        answer = effect_answer(True)
                                                starting = advance_cluster_start(starting, answer, facts)
                                                halted = read_signal(trap) is not None
                                                match halted:
                                                    case True:
                                                        break
                                            match (starting["step"], starting["succeeded"]):
                                                case (None, True):
                                                    cluster, starting = starting["cluster"], None
                                                case (None, False):
                                                    stopped, starting = "harness_fault", None
                                            match halted:
                                                case True:
                                                    break
                                    match (needs_postgres(module), cluster):
                                        case (True, dict()):
                                            tokens = job_tokens(read_token(8), read_token(16), read_token(4))
                                            halted = read_signal(trap) is not None
                                            match halted:
                                                case True:
                                                    break
                                            preparing = begin_fixture_prepare(cluster, tokens)
                                            while preparing["step"] is not None:
                                                answer = None
                                                match preparing["step"]:
                                                    case "make_job_directory":
                                                        answer = effect_answer(make_job_directory(preparing["fixture"]))
                                                    case "run_job_statement":
                                                        answer = effect_answer(run_job_statement(preparing["cluster"], preparing["fixture"], preparing["statement"], preparing["password"]))
                                                    case "remove_job_directory":
                                                        answer = effect_answer(remove_job_directory(preparing["fixture"]))
                                                preparing = advance_fixture_prepare(preparing, answer)
                                                halted = read_signal(trap) is not None
                                                match halted:
                                                    case True:
                                                        break
                                            match (preparing["step"], preparing["succeeded"]):
                                                case (None, True):
                                                    fixtures[number], preparing = preparing["fixture"], None
                                                case (None, False):
                                                    stopped, preparing = "harness_fault", None
                                            match halted:
                                                case True:
                                                    break
                                    match (needs_postgres(module), number in fixtures):
                                        case (False, _) | (True, True):
                                            addresses, usable = {}, True
                                            match listed:
                                                case []:
                                                    pass
                                                case _:
                                                    halted = read_signal(trap) is not None
                                                    match halted:
                                                        case True:
                                                            break
                                                    directory = fixtures[number]["directory"]
                                                    held[number] = open_job_primaries(loaded["fixture"], listed, directory, server_program, search_path)
                                                    match bind_addresses(listed, held[number], directory):
                                                        case {"fault": None, "addresses": bound}:
                                                            addresses = bound
                                                        case _:
                                                            usable = False
                                            match usable:
                                                case True:
                                                    halted = read_signal(trap) is not None
                                                    match halted:
                                                        case True:
                                                            break
                                                    match spawn_worker(root, module, number, bounds, fixtures.get(number), addresses):
                                                        case None:
                                                            pass  # a start failure: the slot has no process, so its send is refused
                                                        case handle:
                                                            live[number] = handle
                                                    halted = read_signal(trap) is not None
                                                    match halted:
                                                        case True:
                                                            break
                                case "send":
                                    match number in live:
                                        case False:
                                            refused.append(number)
                                        case True:
                                            halted = read_signal(trap) is not None
                                            match halted:
                                                case True:
                                                    break
                                            match send_job(live[number], action["job"]):
                                                case False:
                                                    refused.append(number)
                                            halted = read_signal(trap) is not None
                                            match halted:
                                                case True:
                                                    break
                                case "kill":
                                    match number in live:
                                        case True:
                                            kill_worker(live[number])
                                case "reap":
                                    disposed = True
                                    match number in live:
                                        case True:
                                            disposed = reap_worker(live.pop(number))
                                    match number in held:
                                        case True:
                                            # After the process is joined and before its job directory is removed.
                                            closed = close_job_primaries(loaded["fixture"], held[number])
                                            match closed:
                                                case False:
                                                    print_primaries_retained(held[number])
                                            disposed = closed and disposed
                                            del held[number]
                                    match number in fixtures:
                                        case True:
                                            removal = begin_fixture_remove(cluster, fixtures[number])
                                            while removal["step"] is not None:
                                                answer = None
                                                match removal["step"]:
                                                    case "run_job_statement":
                                                        answer = effect_answer(run_job_statement(removal["cluster"], removal["fixture"], removal["statement"], removal["password"]))
                                                    case "remove_job_directory":
                                                        answer = effect_answer(remove_job_directory(removal["fixture"]))
                                                removal = advance_fixture_remove(removal, answer)
                                            del fixtures[number]
                                            disposed = disposed and removal["succeeded"]
                                    match disposed:
                                        case False:
                                            failed.append(action)
                        match (halted, schedule["done"]):
                            case (True, _) | (_, True):
                                break
                        wait_tick()
                        halted = read_signal(trap) is not None
                        match halted:
                            case True:
                                break
                        sights = [read_worker(live[number], number) for number in filter(live.__contains__, schedule["busy"])]
                        schedule = advance_schedule(schedule, sights, refused, read_clock(), bounds)
                    match halted:
                        case True:
                            break
                    for number in list(live):
                        match reap_worker(live.pop(number)):
                            case False:
                                failed.append({"kind": "reap", "worker": number, "job": None})
                    reaped = apply_reaps(schedule["outcomes"], schedule["reasons"], failed)
                    match reaped["stopped"]:
                        case None:
                            pass
                        case cause:
                            stopped = cause
                    match (phase, jobs):
                        case ("unchanged", [_]):
                            baseline = reaped["outcomes"][-1]
                            reasons = reaped["reasons"]
                            match reasons.get(-1) == f"killed at the {bounds['deadline_seconds']}s deadline":
                                case True:
                                    reasons = {-1: f"the unmutated source did not finish within {bounds['deadline_seconds']}s"}
                        case ("changes", _):
                            outcomes = share_results(inventory, reaped["outcomes"])
                            reasons = share_results(inventory, reaped["reasons"])
                            laws = share_results(inventory, schedule["laws"])
                match halted:
                    case True:
                        break
                match (index == last_postgres, cluster):
                    case (True, dict()):
                        stopping = begin_cluster_stop(cluster)
                        while stopping["step"] is not None:
                            answer = None
                            match stopping["step"]:
                                case "stop_server":
                                    answer = effect_answer(stop_server(stopping["cluster"]))
                                case "remove_run":
                                    answer = effect_answer(remove_run(stopping["cluster"]))
                                case "print_retained":
                                    print_retained(stopping["cluster"])
                                    answer = effect_answer(True)
                            stopping = advance_cluster_stop(stopping, answer)
                        cluster = None
                        match stopping["succeeded"]:
                            case False:
                                stopped = "harness_fault"
                halted = read_signal(trap) is not None
                match halted:
                    case True:
                        break
                tally = tally_gate(inventory, outcomes, baseline, declared, stopped)
                match refusal:
                    case None:
                        print_module(module, baseline, tally, inventory, reasons, stopped)
                    case _:
                        print_replication_refusal(module, inventory["unparsed"], refusal)
                match repeats_located(inventory["candidates"]):
                    case True:
                        print_repeat(module)
                match tally["gate_status"]:
                    case 1:
                        repeat_only.append(only_repeat_fails(inventory, tally, baseline, declared is not None, stopped))
            # The publication cutoff: after this read, read_signal is not called again.
            match halted:
                case False:
                    halted = read_signal(trap) is not None
            match halted:
                case False:
                    closing = close_run(repeat_only)
                    match closing["advise"]:
                        case True:
                            print_closing(closing["status"])
                    status = closing["status"]
                    match session["request"]["requested"]:
                        case True:
                            # A report request has exactly one selector, so these are that module's values.
                            status = end_session(session, build_capture(inventory, outcomes, laws, baseline, tally["gate_status"], stopped))
        finally:
            # Processes, then an unfinished unit, then every other Fixture, then the Cluster.
            for number in list(live):
                match halted:
                    case True:
                        kill_worker(live[number])
                reap_worker(live.pop(number))
            for number in list(held):
                leftover = held.pop(number)
                match close_job_primaries(loaded["fixture"], leftover):
                    case False:
                        print_primaries_retained(leftover)
            undo = []
            match preparing:
                case dict():
                    undo.append(("prepare", abandon_fixture_prepare(preparing)))
            match starting:
                case dict():
                    undo.append(("start", abandon_cluster_start(starting)))
            undo.extend([("remove", begin_fixture_remove(cluster, fixture)) for fixture in fixtures.values()])
            match cluster:
                case dict():
                    undo.append(("stop", begin_cluster_stop(cluster)))
            for unit, progress in undo:
                while progress["step"] is not None:
                    answer = None
                    match progress["step"]:
                        case "run_job_statement":
                            answer = effect_answer(run_job_statement(progress["cluster"], progress["fixture"], progress["statement"], progress["password"]))
                        case "remove_job_directory":
                            answer = effect_answer(remove_job_directory(progress["fixture"]))
                        case "stop_server":
                            answer = effect_answer(stop_server(progress["cluster"]))
                        case "read_server_status":
                            answer = status_answer(read_server_status(progress["cluster"]))
                        case "read_server_processes":
                            answer = status_answer(read_server_processes(progress["cluster"]))
                        case "remove_run":
                            answer = effect_answer(remove_run(progress["cluster"]))
                        case "print_retained":
                            print_retained(progress["cluster"])
                            answer = effect_answer(True)
                    match unit:
                        case "prepare":
                            progress = advance_fixture_prepare(progress, answer)
                        case "start":
                            progress = advance_cluster_start(progress, answer, facts)
                        case "remove":
                            progress = advance_fixture_remove(progress, answer)
                        case "stop":
                            progress = advance_cluster_stop(progress, answer)
    finally:
        signalled = release_signals(trap)
    match signalled:
        case None:
            return status
    return 128 + signalled


# inherits: hd=python/honest-mutation/honest-mutation.hd::open_session -> feature=specs/features/honest-mutation.feature::open_session calls the first report door -> test=python/honest-mutation/conformance/probe_open_session_calls_the_first_report_door.py::probe_open_session_calls_the_first_report_door
# hd: open_session
def open_session(argv, root, bounds):
    return open_report(argv, root, bounds)


# inherits: hd=python/honest-mutation/honest-mutation.hd::print_refusal -> feature=specs/features/honest-mutation.feature::print_refusal writes nothing anywhere for an absent or closed stderr -> test=python/honest-mutation/conformance/probe_print_refusal_absent_closed.py::probe_print_refusal_absent_closed
# inherits: hd=python/honest-mutation/honest-mutation.hd::print_refusal -> feature=specs/features/honest-mutation.feature::print_refusal does not raise when stderr cannot be written -> test=python/honest-mutation/conformance/probe_print_refusal_closed_stderr.py::probe_print_refusal_closed_stderr
# inherits: hd=python/honest-mutation/honest-mutation.hd::print_refusal -> feature=specs/features/honest-mutation.feature::print_refusal absorbs a stderr flush that fails -> test=python/honest-mutation/conformance/probe_print_refusal_flush_fails.py::probe_print_refusal_flush_fails
# inherits: hd=python/honest-mutation/honest-mutation.hd::print_refusal -> feature=specs/features/honest-mutation.feature::print_refusal writes the one diagnostic of an invalid request to stderr -> test=python/honest-mutation/conformance/probe_print_refusal_line.py::probe_print_refusal_line
# hd: print_refusal
def print_refusal(fault):
    match fault:
        case {"unit": unit, "refusal": refusal}:
            line = f"mutate: {unit}: {refusal['problem']}: {refusal['remedy']}\n"
        case _:
            line = f"mutate: report not written: {fault['problem']}: {fault['remedy']}\n"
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


# inherits: hd=python/honest-mutation/honest-mutation.hd::end_session -> feature=specs/features/honest-mutation.feature::end_session calls the last report door and answers its status -> test=python/honest-mutation/conformance/probe_end_session_calls_the_last_report_door.py::probe_end_session_calls_the_last_report_door
# hd: end_session
def end_session(session, capture):
    return finish_report(session, capture)


# inherits: hd=python/honest-mutation/honest-mutation.hd::needs_postgres -> feature=specs/features/honest-mutation.feature::needs_postgres is true exactly for persist -> test=python/honest-mutation/conformance/probe_needs_postgres_persist.py::probe_needs_postgres_persist
# hd: needs_postgres
def needs_postgres(module):
    return module == "persist"


# inherits: hd=python/honest-mutation/honest-mutation.hd::read_sources -> feature=specs/features/honest-mutation.feature::read_sources reads the source files in scope -> test=python/honest-mutation/conformance/probe_read_sources_reads_the_files_in_scope.py::probe_read_sources_reads_the_files_in_scope
# hd: read_sources
def read_sources(root, module, only):
    base = pathlib.Path(root, f"honest-{module}", "src")
    sources = []
    for path in filter(lambda path: only is None or only in path.name, sorted((base / f"honest_{module}").rglob("*.py"))):
        names = path.relative_to(base).with_suffix("").parts
        match names[-1]:
            case "__init__":
                names = names[:-1]
        sources.append({"unit": path.relative_to(root).as_posix(), "fqmn": ".".join(names), "path": str(path), "text": path.read_text(encoding="utf-8")})
    return sources


# inherits: hd=python/honest-mutation/honest-mutation.hd::read_changes -> feature=specs/features/honest-mutation.feature::read_changes returns numeric edits only for the units that parsed -> test=python/honest-mutation/conformance/probe_read_changes_parsed_units.py::probe_read_changes_parsed_units
# inherits: hd=python/honest-mutation/honest-mutation.hd::read_changes -> feature=specs/features/honest-mutation.feature::read_changes marks a unit unparsed for each kind of parse trouble -> test=python/honest-mutation/conformance/probe_read_changes_unparsed_units.py::probe_read_changes_unparsed_units
# hd: read_changes
def read_changes(sources):
    changes, unparsed = {}, []
    for source in sources:
        unit = source["unit"]
        match mutate_source(source["text"]):
            case {"numeric_cause": _} as refusal:
                return {"unit": unit, "refusal": refusal}
            case {"problem": _}:
                unparsed.append(unit)
            case found:
                changes[unit] = found
    return {"changes": changes, "unparsed": unparsed}


# inherits: hd=python/honest-mutation/honest-mutation.hd::read_set_aside -> feature=specs/features/honest-mutation.feature::read_set_aside answers an empty object as an empty record -> test=python/honest-mutation/conformance/probe_read_set_aside_empty_object.py::probe_read_set_aside_empty_object
# inherits: hd=python/honest-mutation/honest-mutation.hd::read_set_aside -> feature=specs/features/honest-mutation.feature::read_set_aside answers NOTHING for each form of malformed record -> test=python/honest-mutation/conformance/probe_read_set_aside_malformed.py::probe_read_set_aside_malformed
# inherits: hd=python/honest-mutation/honest-mutation.hd::read_set_aside -> feature=specs/features/honest-mutation.feature::read_set_aside answers NOTHING for a directory in place of the record -> test=python/honest-mutation/conformance/probe_read_set_aside_directory.py::probe_read_set_aside_directory
# inherits: hd=python/honest-mutation/honest-mutation.hd::read_set_aside -> feature=specs/features/honest-mutation.feature::read_set_aside answers empty for an absent record and NOTHING for a bad one -> test=python/honest-mutation/conformance/probe_read_set_aside_states.py::probe_read_set_aside_states
# hd: read_set_aside
def read_set_aside(root, module):
    repeats = []
    try:
        with open(os.path.join(root, f"honest-{module}", "conformance", "mutants_setaside.json"), "rb") as handle:
            data = handle.read()
        record = json.loads(data.decode("utf-8"), object_pairs_hook=lambda pairs: repeats.append(len(pairs) - len(dict(pairs))) or dict(pairs))
        match record:
            case dict():
                match (not any(repeats), all(map(lambda value: isinstance(value, str), record.values()))):
                    case (True, True):
                        # A surrogate code point cannot be encoded, and makes the record malformed.
                        "".join((*record, *record.values())).encode("utf-8")
                        return record
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, RecursionError):
        return None
    return None


# inherits: hd=python/honest-mutation/honest-mutation.hd::read_clock -> feature=specs/features/honest-mutation.feature::read_clock reads the monotonic clock -> test=python/honest-mutation/conformance/probe_read_clock_reads_the_monotonic_clock.py::probe_read_clock_reads_the_monotonic_clock
# hd: read_clock
def read_clock():
    return time.monotonic()


# inherits: hd=python/honest-mutation/honest-mutation.hd::wait_tick -> feature=specs/features/honest-mutation.feature::wait_tick waits the poll interval and answers NOTHING -> test=python/honest-mutation/conformance/probe_wait_tick_waits_the_poll_interval.py::probe_wait_tick_waits_the_poll_interval
# hd: wait_tick
def wait_tick():
    time.sleep(0.002)


# inherits: hd=python/honest-mutation/honest-mutation.hd::load_fixture -> feature=specs/features/honest-mutation.feature::load_fixture loads the module under the root and refuses anything less -> test=python/honest-mutation/conformance/probe_replication_fixture_protocol.py::probe_replication_fixture_protocol
# hd: load_fixture
def load_fixture(root, module):
    path = os.path.join(root, f"honest-{module}", "conformance", "replication_fixture.py")
    refused = {"fixture": None, "fault": {"code": "fixture_unloadable", "advice": "the suite has no loadable replication_fixture.py"}}
    try:
        spec = importlib.util.spec_from_file_location("honest_replication_fixture", path)
        loaded = importlib.util.module_from_spec(spec)
        sys.modules["honest_replication_fixture"] = loaded
        spec.loader.exec_module(loaded)
    except BaseException:
        return refused
    match all(callable(getattr(loaded, name, None)) for name in ("preflight", "open_primary", "close_primary")):
        case True:
            return {"fixture": loaded, "fault": None}
    return refused


# inherits: hd=python/honest-mutation/honest-mutation.hd::required_laws -> feature=specs/features/honest-mutation.feature::required_laws refuses an empty list of an isolated module -> test=python/honest-mutation/conformance/probe_required_laws.py::probe_required_laws
# hd: required_laws
def required_laws(module, listed):
    match (module, listed):
        case ("persist", []):
            return None
    return listed


# inherits: hd=python/honest-mutation/honest-mutation.hd::law_fault -> feature=specs/features/honest-mutation.feature::law_fault names why a law list refuses a module -> test=python/honest-mutation/conformance/probe_law_fault.py::probe_law_fault
# hd: law_fault
def law_fault(read, listed, holds_primaries):
    match (read, listed, holds_primaries):
        case (None, _, _):
            return {"code": "replication_laws_unusable", "advice": "conformance/replication_laws.json cannot be read as a list of law names"}
        case (_, None, _):
            return {"code": "replication_laws_missing", "advice": "this module requires conformance/replication_laws.json with at least one law"}
        case (_, [_, *_], False):
            return {"code": "replication_laws_unsupported", "advice": "this module lists replication laws and has no job directory to hold a primary"}
    return None


# inherits: hd=python/honest-mutation/honest-mutation.hd::run_preflight -> feature=specs/features/honest-mutation.feature::run_preflight calls the fixture preflight -> test=python/honest-mutation/conformance/probe_replication_fixture_protocol.py::probe_replication_fixture_protocol
# hd: run_preflight
def run_preflight(fixture, server_program, search_path):
    return fixture.preflight(server_program, search_path)


# inherits: hd=python/honest-mutation/honest-mutation.hd::open_job_primaries -> feature=specs/features/honest-mutation.feature::open_job_primaries opens one primary for each law and stops at the first fault -> test=python/honest-mutation/conformance/probe_replication_fixture_protocol.py::probe_replication_fixture_protocol
# hd: open_job_primaries
def open_job_primaries(fixture, laws, directory, server_program, search_path):
    primaries = []
    try:
        for law in laws:
            opened = fixture.open_primary(law, os.path.join(directory, f"primary-{law}"), server_program, search_path)
            match opened:
                case {"code": _}:
                    return {"primaries": primaries, "fault": opened}
            primaries.append(opened)
    except BaseException:
        for primary in primaries:
            with contextlib.suppress(Exception):
                fixture.close_primary(primary)
        raise
    return {"primaries": primaries, "fault": None}


# inherits: hd=python/honest-mutation/honest-mutation.hd::close_job_primaries -> feature=specs/features/honest-mutation.feature::close_job_primaries closes every held primary -> test=python/honest-mutation/conformance/probe_replication_fixture_protocol.py::probe_replication_fixture_protocol
# hd: close_job_primaries
def close_job_primaries(fixture, held):
    closed = []
    for primary in held["primaries"]:
        answer = False
        with contextlib.suppress(Exception):
            answer = fixture.close_primary(primary)
        closed.append(answer)
    return all(closed)


# inherits: hd=python/honest-mutation/honest-mutation.hd::print_primaries_retained -> feature=specs/features/honest-mutation.feature::print_primaries_retained names only the ports -> test=python/honest-mutation/conformance/probe_print_primaries_retained_names_only_the_ports.py::probe_print_primaries_retained_names_only_the_ports
# hd: print_primaries_retained
def print_primaries_retained(held):
    ports = ", ".join(str(primary["port"]) for primary in held["primaries"])
    with contextlib.suppress(OSError, ValueError):
        sys.stderr.write(f"mutate: replication primary cleanup is incomplete: ports {ports}.\n")
        sys.stderr.flush()


# inherits: hd=python/honest-mutation/honest-mutation.hd::spawn_worker -> feature=specs/features/honest-mutation.feature::spawn_worker keeps an earlier job's audit hook out of the next job -> test=python/honest-mutation/conformance/probe_spawn_worker_audit_hook.py::probe_spawn_worker_audit_hook
# inherits: hd=python/honest-mutation/honest-mutation.hd::spawn_worker -> feature=specs/features/honest-mutation.feature::spawn_worker gives the next job a working directory after an earlier job deleted its own -> test=python/honest-mutation/conformance/probe_spawn_worker_deleted_cwd.py::probe_spawn_worker_deleted_cwd
# inherits: hd=python/honest-mutation/honest-mutation.hd::spawn_worker -> feature=specs/features/honest-mutation.feature::spawn_worker starts a fresh interpreter that inherits no state of the parent -> test=python/honest-mutation/conformance/probe_spawn_worker_fresh_interpreter.py::probe_spawn_worker_fresh_interpreter
# inherits: hd=python/honest-mutation/honest-mutation.hd::spawn_worker -> feature=specs/features/honest-mutation.feature::spawn_worker hands its worker the given root -> test=python/honest-mutation/conformance/probe_spawn_worker_given_root.py::probe_spawn_worker_given_root
# inherits: hd=python/honest-mutation/honest-mutation.hd::spawn_worker -> feature=specs/features/honest-mutation.feature::spawn_worker starts one new process for one job -> test=python/honest-mutation/conformance/probe_spawn_worker_pipes.py::probe_spawn_worker_pipes
# inherits: hd=python/honest-mutation/honest-mutation.hd::spawn_worker -> feature=specs/features/honest-mutation.feature::spawn_worker answers NOTHING when its process does not start -> test=python/honest-mutation/conformance/probe_spawn_worker_start_failed.py::probe_spawn_worker_start_failed
# hd: spawn_worker
def spawn_worker(root, module, worker, bounds, fixture, addresses):
    context = multiprocessing.get_context("spawn")
    ends, handle = [], None
    try:
        try:
            ends.extend(context.Pipe(duplex=False))
            ends.extend(context.Pipe(duplex=False))
            task_receive, task_send, result_receive, result_send = ends
            held = None
            match controller_copy(__file__):
                case None:
                    pass
                case copy:
                    # The lock is taken before the worker exists and handed to it, so it is held without a break; a launcher killed at any instant leaves a copy its worker still holds.
                    held = hold_lock(copy)
                    match held:
                        case None:
                            # Only where no lock can be taken, the lease covers the interval before the worker records itself.
                            pathlib.Path(copy, f"lease-{secrets.token_hex(4)}.json").write_text(json.dumps({"expires": time.time() + LEASE_SECONDS}), encoding="utf-8")
                        case _:
                            ends.append(held)
            process = context.Process(target=serve_jobs, args=(root, module, worker, bounds["timeout_seconds"], task_receive, result_send, fixture, addresses, held), daemon=True)
            process.start()
        except Exception:
            return None
        try:
            # The parent drops the worker's ends so that a dead worker refuses a task and ends its result pipe.
            task_receive.close()
            result_send.close()
            match held:
                case None:
                    pass
                case _:
                    held.close()
        except BaseException as error:
            # No result is declared for a failed kill or join, so either one raises from here.
            process.kill()
            process.join()
            match error:
                case Exception():
                    return None
            raise
        handle = {"process": process, "tasks": task_send, "results": result_receive, "tree": str(pathlib.Path(tempfile.gettempdir()) / f"{JOB_TREE_PREFIX}{process.pid}")}
    finally:
        match handle:
            case None:
                for pipe_end in ends:
                    with contextlib.suppress(OSError):
                        pipe_end.close()
    return handle


# inherits: hd=python/honest-mutation/honest-mutation.hd::send_job -> feature=specs/features/honest-mutation.feature::send_job answers false when the pipe refuses the task -> test=python/honest-mutation/conformance/probe_send_job_answers_false_when_the_pipe_refuses.py::probe_send_job_answers_false_when_the_pipe_refuses
# hd: send_job
def send_job(process, job):
    try:
        process["tasks"].send(job)
    except (OSError, ValueError):
        return False
    return True


# inherits: hd=python/honest-mutation/honest-mutation.hd::read_worker -> feature=specs/features/honest-mutation.feature::read_worker carries a received message dict as the Sight's message -> test=python/honest-mutation/conformance/probe_read_worker_message.py::probe_read_worker_message
# inherits: hd=python/honest-mutation/honest-mutation.hd::read_worker -> feature=specs/features/honest-mutation.feature::read_worker treats a message with an unknown ending as a failed channel -> test=python/honest-mutation/conformance/probe_read_worker_unknown_ending.py::probe_read_worker_unknown_ending
# inherits: hd=python/honest-mutation/honest-mutation.hd::read_worker -> feature=specs/features/honest-mutation.feature::read_worker takes one look at a worker without blocking -> test=python/honest-mutation/conformance/probe_read_worker_takes_one_look_without_blocking.py::probe_read_worker_takes_one_look_without_blocking
# inherits: hd=python/honest-mutation/honest-mutation.hd::read_worker -> feature=specs/features/honest-mutation.feature::read_worker marks a receive error as a failed channel -> test=python/honest-mutation/conformance/probe_read_worker_marks_a_receive_error_as_a_failed_channel.py::probe_read_worker_marks_a_receive_error_as_a_failed_channel
# hd: read_worker
def read_worker(process, worker):
    # Liveness is read first, so a worker that sends and then exits is not seen as dead with nothing sent.
    alive = process["process"].is_alive()
    has_result, channel_failed, message, resident = False, False, None, None
    try:
        match process["results"].poll():
            case True:
                message = process["results"].recv()
                has_result = True
                match message["ending"]:
                    case "returned" | "exit_zero" | "exit_nonzero" | "alarm" | "memory_error" | "os_error" | "storage_error" | "suite_exception" | "worker_exception" | "cleanup_failed" | "fixture_fault":
                        pass
                    case _:
                        message, channel_failed = None, True
    except (EOFError, OSError):
        channel_failed = True
    match (alive, has_result):
        case (True, False):
            listed = subprocess.run(["ps", "-o", "rss=", "-p", str(process["process"].pid)], capture_output=True, text=True).stdout.split()
            match listed:
                case [kilobytes]:
                    resident = int(kilobytes) * 1024
    return {"worker": worker, "alive": alive, "has_result": has_result, "channel_failed": channel_failed, "message": message, "resident_bytes": resident}


# inherits: hd=python/honest-mutation/honest-mutation.hd::kill_worker -> feature=specs/features/honest-mutation.feature::kill_worker kills one worker -> test=python/honest-mutation/conformance/probe_kill_worker_kills_one_worker.py::probe_kill_worker_kills_one_worker
# hd: kill_worker
def kill_worker(process):
    process["process"].kill()


# inherits: hd=python/honest-mutation/honest-mutation.hd::reap_worker -> feature=specs/features/honest-mutation.feature::reap_worker lets a stopping worker exit and kills one that stays past 2 seconds -> test=python/honest-mutation/conformance/probe_reap_worker_stop_or_kill.py::probe_reap_worker_stop_or_kill
# inherits: hd=python/honest-mutation/honest-mutation.hd::reap_worker -> feature=specs/features/honest-mutation.feature::reap_worker disposes of one process and touches no fixture -> test=python/honest-mutation/conformance/probe_reap_worker_disposes_of_one_process_and_touches_no_fixture.py::probe_reap_worker_disposes_of_one_process_and_touches_no_fixture
# hd: reap_worker
def reap_worker(process):
    try:
        try:
            process["tasks"].send(None)
        except (OSError, ValueError):
            pass  # a worker that is gone needs no stop message
        process["process"].join(timeout=2)
        match process["process"].is_alive():
            case True:
                process["process"].kill()
                process["process"].join()
        process["tasks"].close()
        process["results"].close()
        match process:
            case {"tree": top}:
                remove_job_tree(top)
    except (OSError, ValueError):
        return False
    return True


# inherits: hd=python/honest-mutation/honest-mutation.hd::catch_signals -> feature=specs/features/honest-mutation.feature::catch_signals leaves an ignored signal ignored -> test=python/honest-mutation/conformance/probe_catch_signals_ignored.py::probe_catch_signals_ignored
# inherits: hd=python/honest-mutation/honest-mutation.hd::catch_signals -> feature=specs/features/honest-mutation.feature::catch_signals installs one recording handler for SIGINT and SIGTERM -> test=python/honest-mutation/conformance/probe_catch_signals_records.py::probe_catch_signals_records
# hd: catch_signals
def catch_signals():
    received, previous = [], {}
    # One handler for both. It only records, so no effect is interrupted by a raise.
    record = lambda number, frame: received.append(number)
    for number in (signal.SIGINT, signal.SIGTERM):
        match signal.getsignal(number):
            case signal.SIG_IGN:
                pass
            case handler:
                previous[number] = handler
                signal.signal(number, record)
    return {"previous": previous, "received": received}


# inherits: hd=python/honest-mutation/honest-mutation.hd::read_signal -> feature=specs/features/honest-mutation.feature::read_signal answers the first supported signal without clearing it -> test=python/honest-mutation/conformance/probe_read_signal_first.py::probe_read_signal_first
# hd: read_signal
def read_signal(trap):
    return next(iter(trap["received"]), None)


# inherits: hd=python/honest-mutation/honest-mutation.hd::release_signals -> feature=specs/features/honest-mutation.feature::release_signals restores the previous handlers when no signal was recorded -> test=python/honest-mutation/conformance/probe_release_signals_quiet.py::probe_release_signals_quiet
# inherits: hd=python/honest-mutation/honest-mutation.hd::release_signals -> feature=specs/features/honest-mutation.feature::release_signals raises the recorded signal again after restoring the handlers -> test=python/honest-mutation/conformance/probe_release_signals_raises_again.py::probe_release_signals_raises_again
# inherits: hd=python/honest-mutation/honest-mutation.hd::release_signals -> feature=specs/features/honest-mutation.feature::release_signals answers the number when the restored handler returns -> test=python/honest-mutation/conformance/probe_release_signals_answers_number.py::probe_release_signals_answers_number
# hd: release_signals
def release_signals(trap):
    for number, handler in trap["previous"].items():
        signal.signal(number, handler)
    # Read after the restore, so a signal recorded up to this point is not missed.
    received = next(iter(trap["received"]), None)
    match received:
        case None:
            pass
        case number:
            signal.raise_signal(number)
    return received
