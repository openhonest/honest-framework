"""Read run evidence and manage cluster and fixture lifetimes."""

import contextlib
import io
import json
import os
import pathlib
import re
import secrets
import shutil
import signal
import stat
import subprocess
import sys
import urllib.parse

# inherits: hd=python/honest-mutation/honest-mutation.hd::read_identity -> feature=specs/features/honest-mutation.feature::read_identity answers the effective user id and the process id -> test=python/honest-mutation/conformance/probe_read_identity_answers_the_effective_user_id_and_the_pr.py::probe_read_identity_answers_the_effective_user_id_and_the_pr
# hd: read_identity
def read_identity():
    return {"uid": os.geteuid(), "pid": os.getpid()}


# inherits: hd=python/honest-mutation/honest-mutation.hd::read_binaries -> feature=specs/features/honest-mutation.feature::read_binaries answers in order the places that hold all three programs -> test=python/honest-mutation/conformance/probe_read_binaries_answers_in_order_the_places_that_hold_al.py::probe_read_binaries_answers_in_order_the_places_that_hold_al
# hd: read_binaries
def read_binaries(places):
    return list(filter(lambda place: all(os.path.isfile(os.path.join(place, name)) and os.access(os.path.join(place, name), os.X_OK) for name in ("initdb", "pg_ctl", "psql")), places))


# inherits: hd=python/honest-mutation/honest-mutation.hd::read_started -> feature=specs/features/honest-mutation.feature::read_started answers the stripped start time or NOTHING -> test=python/honest-mutation/conformance/probe_read_started_answers_the_stripped_start_time_or_nothi.py::probe_read_started_answers_the_stripped_start_time_or_nothi
# hd: read_started
def read_started(pid):
    try:
        listed = subprocess.run(["ps", "-o", "lstart=", "-p", str(pid)], capture_output=True, text=True, timeout=10, check=True)
    except (OSError, subprocess.SubprocessError):
        return None
    return listed.stdout.strip()


# inherits: hd=python/honest-mutation/honest-mutation.hd::read_token -> feature=specs/features/honest-mutation.feature::read_token answers size random bytes as hexadecimal digits -> test=python/honest-mutation/conformance/probe_read_token_answers_size_random_bytes_as_hexadecimal.py::probe_read_token_answers_size_random_bytes_as_hexadecimal
# hd: read_token
def read_token(size):
    return secrets.token_hex(size)


# inherits: hd=python/honest-mutation/honest-mutation.hd::read_base -> feature=specs/features/honest-mutation.feature::read_base answers one lstat of the base -> test=python/honest-mutation/conformance/probe_read_base_answers_one_lstat_of_the_base.py::probe_read_base_answers_one_lstat_of_the_base
# hd: read_base
def read_base(base):
    try:
        found = os.lstat(base)
    except OSError:
        return None
    return {"is_directory": stat.S_ISDIR(found.st_mode), "owner": found.st_uid, "mode": stat.S_IMODE(found.st_mode)}


# inherits: hd=python/honest-mutation/honest-mutation.hd::read_server_status -> feature=specs/features/honest-mutation.feature::read_server_status answers the pg_ctl status exit or NOTHING -> test=python/honest-mutation/conformance/probe_read_server_status_answers_the_pg_ctl_status_exit_or_nothin.py::probe_read_server_status_answers_the_pg_ctl_status_exit_or_nothin
# hd: read_server_status
def read_server_status(cluster):
    command = [os.path.join(cluster["binaries"], "pg_ctl"), "-D", os.path.join(cluster["directory"], "data"), "status"]
    try:
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        return None
    try:
        process.communicate(timeout=10)
    except subprocess.TimeoutExpired:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
        process.wait()
        return None
    return process.returncode


# inherits: hd=python/honest-mutation/honest-mutation.hd::read_server_processes -> feature=specs/features/honest-mutation.feature::read_server_processes answers the pgrep exit or NOTHING -> test=python/honest-mutation/conformance/probe_read_server_processes_answers_the_pgrep_exit_or_nothing.py::probe_read_server_processes_answers_the_pgrep_exit_or_nothing
# hd: read_server_processes
def read_server_processes(cluster):
    command = ["/usr/bin/pgrep", "-f", os.path.join(cluster["directory"], "data")]
    try:
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        return None
    try:
        process.communicate(timeout=10)
    except subprocess.TimeoutExpired:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
        process.wait()
        return None
    return process.returncode


# inherits: hd=python/honest-mutation/honest-mutation.hd::read_parent -> feature=specs/features/honest-mutation.feature::read_parent answers the identity of the run parent and of every folder above it -> test=python/honest-mutation/conformance/probe_read_parent_follows_a_link.py::probe_read_parent_follows_a_link
# hd: read_parent
def read_parent(run_parent):
    try:
        entry, target = os.lstat(run_parent), os.stat(run_parent)
        resolved = os.path.realpath(run_parent, strict=True)
        reached = os.lstat(resolved)
        above = [os.lstat(folder) for folder in pathlib.PurePosixPath(resolved).parents]
    except OSError:
        return None
    facts = lambda found: {"is_directory": stat.S_ISDIR(found.st_mode), "owner": found.st_uid, "mode": stat.S_IMODE(found.st_mode)}
    return {"resolved": resolved, "entry": facts(entry), "target": facts(target), "target_identity": f"{target.st_dev}:{target.st_ino}",
            "resolved_identity": f"{reached.st_dev}:{reached.st_ino}", "ancestors": list(map(facts, above))}


# inherits: hd=python/honest-mutation/honest-mutation.hd::run_base -> feature=specs/features/honest-mutation.feature::run_base builds a path only under a verified parent -> test=python/honest-mutation/conformance/probe_run_base_builds_only_under_a_verified_parent.py::probe_run_base_builds_only_under_a_verified_parent
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_base -> feature=specs/features/honest-mutation.feature::run_base refuses a parent that another user could substitute -> test=python/honest-mutation/conformance/probe_run_base_refuses_a_replaceable_folder_above.py::probe_run_base_refuses_a_replaceable_folder_above
# hd: run_base
def run_base(run_parent, parent, uid):
    match parent:
        case None:
            return None
    target = parent["target"]
    system = target["owner"] == 0 and bool(target["mode"] & stat.S_ISVTX)
    private = target["owner"] == uid and not target["mode"] & 0o022
    direct = parent["resolved"] == run_parent and parent["entry"]["is_directory"] and (system or private)
    # The one link accepted anywhere on the path: the system's own /tmp.
    alias = (run_parent, parent["resolved"], parent["entry"]["owner"]) == ("/tmp", "/private/tmp", 0) and system
    kept = all(map(lambda above: above["is_directory"] and above["owner"] in (0, uid) and bool(not above["mode"] & 0o022 or above["mode"] & stat.S_ISVTX), parent["ancestors"]))
    named = os.path.isabs(run_parent) and os.path.normpath(run_parent) == run_parent
    same = target["is_directory"] and parent["target_identity"] == parent["resolved_identity"]
    match (named, same, kept, direct or alias):
        case (True, True, True, True):
            return f"{run_parent}/honest-mutation-{uid}"
    return None


# inherits: hd=python/honest-mutation/honest-mutation.hd::run_facts -> feature=specs/features/honest-mutation.feature::run_facts collects the pulled values unchanged -> test=python/honest-mutation/conformance/probe_run_facts_collects_the_pulled_values_unchanged.py::probe_run_facts_collects_the_pulled_values_unchanged
# hd: run_facts
def run_facts(identity, base, binaries, run_token, admin_password, started):
    return {"identity": identity, "base": base, "binaries": binaries, "run_token": run_token, "admin_password": admin_password, "started": started}


# inherits: hd=python/honest-mutation/honest-mutation.hd::job_tokens -> feature=specs/features/honest-mutation.feature::job_tokens collects the three tokens unchanged -> test=python/honest-mutation/conformance/probe_job_tokens_collects_the_three_tokens_unchanged.py::probe_job_tokens_collects_the_three_tokens_unchanged
# hd: job_tokens
def job_tokens(name, password, directory):
    return {"name": name, "password": password, "directory": directory}


# inherits: hd=python/honest-mutation/honest-mutation.hd::effect_answer -> feature=specs/features/honest-mutation.feature::effect_answer carries the answer of a door -> test=python/honest-mutation/conformance/probe_effect_answer_carries_the_answer_of_a_door.py::probe_effect_answer_carries_the_answer_of_a_door
# hd: effect_answer
def effect_answer(succeeded):
    return {"succeeded": succeeded, "status": None, "base": None}


# inherits: hd=python/honest-mutation/honest-mutation.hd::base_answer -> feature=specs/features/honest-mutation.feature::base_answer fails only for NOTHING -> test=python/honest-mutation/conformance/probe_base_answer_fails_only_for_nothing.py::probe_base_answer_fails_only_for_nothing
# hd: base_answer
def base_answer(base):
    return {"succeeded": base is not None, "status": None, "base": base}


# inherits: hd=python/honest-mutation/honest-mutation.hd::status_answer -> feature=specs/features/honest-mutation.feature::status_answer fails only for NOTHING -> test=python/honest-mutation/conformance/probe_status_answer_fails_only_for_nothing.py::probe_status_answer_fails_only_for_nothing
# hd: status_answer
def status_answer(status):
    return {"succeeded": status is not None, "status": status, "base": None}


# inherits: hd=python/honest-mutation/honest-mutation.hd::search_places -> feature=specs/features/honest-mutation.feature::search_places lists PATH entries before the fixed directories -> test=python/honest-mutation/conformance/probe_search_places_lists_path_entries_before_the_fixed_dire.py::probe_search_places_lists_path_entries_before_the_fixed_dire
# hd: search_places
def search_places(listed):
    match listed:
        case None:
            entries = []
        case _:
            entries = list(filter(None, listed.split(os.pathsep)))
    return [*entries, "/opt/homebrew/opt/postgresql@17/bin", "/opt/homebrew/bin", "/usr/local/bin", "/usr/lib/postgresql/17/bin", "/usr/lib/postgresql/16/bin", "/usr/bin"]


# inherits: hd=python/honest-mutation/honest-mutation.hd::begin_cluster_start -> feature=specs/features/honest-mutation.feature::begin_cluster_start finishes failed when no place holds the programs -> test=python/honest-mutation/conformance/probe_begin_cluster_start_finishes_failed_when_no_place_holds_the.py::probe_begin_cluster_start_finishes_failed_when_no_place_holds_the
# inherits: hd=python/honest-mutation/honest-mutation.hd::begin_cluster_start -> feature=specs/features/honest-mutation.feature::begin_cluster_start names the run under its base from its tokens -> test=python/honest-mutation/conformance/probe_begin_cluster_start_names_the_run_under_the_fixed_base_from.py::probe_begin_cluster_start_names_the_run_under_the_fixed_base_from
# inherits: hd=python/honest-mutation/honest-mutation.hd::begin_cluster_start -> feature=specs/features/honest-mutation.feature::begin_cluster_start performs nothing without a built base -> test=python/honest-mutation/conformance/probe_begin_cluster_start_needs_a_built_base.py::probe_begin_cluster_start_needs_a_built_base
# hd: begin_cluster_start
def begin_cluster_start(facts):
    progress = {"step": None, "phase": "done", "cluster": None, "catalog": None, "recorded": False, "launched": False, "server_status": None, "initialized": False, "succeeded": False, "start_unproven": False}
    match (facts["base"], facts["binaries"]):
        case (str(), [binaries, *_]):
            directory = f"{facts['base']}/{facts['identity']['pid']}-{facts['run_token']}"
            cluster = {"directory": directory, "socket": f"{directory}/s", "binaries": binaries, "admin_password": facts["admin_password"], "connections_per_job": 5}
            return {**progress, "step": "make_base", "phase": "setup", "cluster": cluster}
    return progress


# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_cluster_start -> feature=specs/features/honest-mutation.feature::advance_cluster_start asks the setup steps in order -> test=python/honest-mutation/conformance/probe_advance_cluster_start_asks_the_setup_steps_in_order.py::probe_advance_cluster_start_asks_the_setup_steps_in_order
# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_cluster_start -> feature=specs/features/honest-mutation.feature::advance_cluster_start removes a failed start only when no server remains -> test=python/honest-mutation/conformance/probe_advance_cluster_start_removes_a_failed_start_only_when_no_serv.py::probe_advance_cluster_start_removes_a_failed_start_only_when_no_serv
# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_cluster_start -> feature=specs/features/honest-mutation.feature::advance_cluster_start keeps a start that never succeeded unless the stop succeeds -> test=python/honest-mutation/conformance/probe_advance_cluster_start_keeps_a_start_that_never_succeeded.py::probe_advance_cluster_start_keeps_a_start_that_never_succeeded
# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_cluster_start -> feature=specs/features/honest-mutation.feature::advance_cluster_start removes the run when it fails before the server is asked to start -> test=python/honest-mutation/conformance/probe_advance_cluster_start_removes_the_run_when_it_fails_before_the.py::probe_advance_cluster_start_removes_the_run_when_it_fails_before_the
# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_cluster_start -> feature=specs/features/honest-mutation.feature::advance_cluster_start stops before the owner record without further effect -> test=python/honest-mutation/conformance/probe_advance_cluster_start_stops_before_the_owner_record_without_fu.py::probe_advance_cluster_start_stops_before_the_owner_record_without_fu
# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_cluster_start -> feature=specs/features/honest-mutation.feature::advance_cluster_start stops the server when it fails after the start was asked -> test=python/honest-mutation/conformance/probe_advance_cluster_start_stops_the_server_when_it_fails_after_the.py::probe_advance_cluster_start_stops_the_server_when_it_fails_after_the
# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_cluster_start -> feature=specs/features/honest-mutation.feature::advance_cluster_start accepts only a base the user owns with mode 0700 -> test=python/honest-mutation/conformance/probe_wrong_base_owner_or_mode_is_refused.py::probe_wrong_base_owner_or_mode_is_refused
# hd: advance_cluster_start
def advance_cluster_start(progress, answer, facts):
    finished = {**progress, "step": None, "phase": "done", "catalog": None, "succeeded": False}
    retained = {**progress, "step": "print_retained"}
    match (progress["phase"], progress["step"]):
        case ("stopping", _):
            stopping = advance_cluster_stop(progress, answer)
            match (stopping["step"], stopping["succeeded"]):
                case (None, True):
                    return finished
                case ("print_retained", _):
                    match (progress["step"], progress["start_unproven"]):
                        case ("stop_server", True):
                            # A server that never reported started can appear after any look for it.
                            return stopping
                    # The failed stop is verified before anything is printed.
                    return {**progress, "step": "read_server_status", "phase": "verifying"}
            return stopping
        case ("verifying", "read_server_status"):
            match answer["status"]:
                case 3:
                    return {**progress, "step": "read_server_processes", "server_status": 3}
            return {**retained, "server_status": answer["status"]}
        case ("verifying", "read_server_processes"):
            match answer["status"]:
                case 1:
                    return {**progress, "step": "remove_run", "phase": "removing"}
            return retained
        case ("removing", "remove_run"):
            match answer["succeeded"]:
                case False:
                    return retained
            return finished
        case (_, "print_retained"):
            return finished
    # Setup from here. initialized carries the answer of run_initdb across remove_password_file.
    match (progress["step"], answer["succeeded"]):
        case ("read_base", True):
            base = answer["base"]
            passed = (base["is_directory"], base["owner"], base["mode"]) == (True, facts["identity"]["uid"], 0o700) and facts["started"] is not None
        case ("run_initdb", initialized):
            return {**progress, "step": "remove_password_file", "initialized": initialized}
        case ("remove_password_file", removed):
            passed = removed and progress["initialized"]
        case (_, succeeded):
            passed = succeeded
    match passed:
        case False:
            recorded = progress["recorded"] and progress["step"] != "write_owner_record"
            match (recorded, progress["launched"]):
                case (False, _):
                    return {**finished, "recorded": False}
                case (True, False):
                    return {**progress, "step": "remove_run", "phase": "removing", "succeeded": False}
            return {**begin_cluster_stop(progress["cluster"]), "start_unproven": progress["step"] == "start_server"}
    match (progress["step"], progress["catalog"]):
        case ("revoke_connect", "postgres"):
            return {**progress, "catalog": "template1"}
        case ("revoke_connect", "template1"):
            return {**finished, "succeeded": True}
    following = {"make_base": "read_base", "read_base": "write_owner_record", "write_owner_record": "make_run_directories", "make_run_directories": "write_password_file",
                 "write_password_file": "run_initdb", "remove_password_file": "append_config", "append_config": "start_server", "start_server": "revoke_connect"}[progress["step"]]
    advanced = {**progress, "step": following, "succeeded": False}
    match following:
        case "write_owner_record":
            return {**advanced, "recorded": True}
        case "start_server":
            return {**advanced, "launched": True}
        case "revoke_connect":
            return {**advanced, "catalog": "postgres"}
    return advanced


# inherits: hd=python/honest-mutation/honest-mutation.hd::abandon_cluster_start -> feature=specs/features/honest-mutation.feature::abandon_cluster_start recovers by what was already asked -> test=python/honest-mutation/conformance/probe_abandon_cluster_start_recovers_by_what_was_already_asked.py::probe_abandon_cluster_start_recovers_by_what_was_already_asked
# hd: abandon_cluster_start
def abandon_cluster_start(progress):
    match (progress["phase"], progress["recorded"], progress["launched"]):
        case ("setup", False, _):
            return {**progress, "step": None, "phase": "done", "catalog": None, "succeeded": False}
        case ("setup", True, False):
            return {**progress, "step": "remove_run", "phase": "removing", "catalog": None, "succeeded": False}
        case ("setup", True, True):
            return {**begin_cluster_stop(progress["cluster"]), "start_unproven": progress["step"] == "start_server"}
    return progress


# inherits: hd=python/honest-mutation/honest-mutation.hd::begin_cluster_stop -> feature=specs/features/honest-mutation.feature::begin_cluster_stop begins with the server stop -> test=python/honest-mutation/conformance/probe_begin_cluster_stop_begins_with_the_server_stop.py::probe_begin_cluster_stop_begins_with_the_server_stop
# hd: begin_cluster_stop
def begin_cluster_stop(cluster):
    return {"step": "stop_server", "phase": "stopping", "cluster": cluster, "catalog": None, "recorded": True, "launched": True, "server_status": None, "initialized": False, "succeeded": False, "start_unproven": False}


# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_cluster_stop -> feature=specs/features/honest-mutation.feature::advance_cluster_stop removes the run only after the server stopped -> test=python/honest-mutation/conformance/probe_advance_cluster_stop_removes_the_run_only_after_the_server_st.py::probe_advance_cluster_stop_removes_the_run_only_after_the_server_st
# hd: advance_cluster_stop
def advance_cluster_stop(progress, answer):
    match (progress["step"], answer["succeeded"]):
        case ("stop_server", True):
            return {**progress, "step": "remove_run"}
        case ("stop_server", False) | ("remove_run", False):
            return {**progress, "step": "print_retained"}
    return {**progress, "step": None, "phase": "done", "succeeded": progress["step"] == "remove_run" and answer["succeeded"]}


# inherits: hd=python/honest-mutation/honest-mutation.hd::begin_fixture_prepare -> feature=specs/features/honest-mutation.feature::begin_fixture_prepare names a fixture inside the run from its tokens -> test=python/honest-mutation/conformance/probe_begin_fixture_prepare_names_a_fixture_inside_the_run_from_its.py::probe_begin_fixture_prepare_names_a_fixture_inside_the_run_from_its
# inherits: hd=python/honest-mutation/honest-mutation.hd::begin_fixture_prepare -> feature=specs/features/honest-mutation.feature::begin_fixture_prepare encodes every value of the target -> test=python/mutate_report_run_conformance/probe_begin_fixture_prepare_encodes_every_value_of_the_target.py::probe_begin_fixture_prepare_encodes_every_value_of_the_target
# inherits: hd=python/honest-mutation/honest-mutation.hd::begin_fixture_prepare -> feature=specs/features/honest-mutation.feature::begin_fixture_prepare names a target persist opens on the local socket -> test=python/mutate_report_run_conformance/probe_begin_fixture_prepare_names_a_target_persist_opens_on_the_local_socket.py::probe_begin_fixture_prepare_names_a_target_persist_opens_on_the_local_socket
# hd: begin_fixture_prepare
def begin_fixture_prepare(cluster, tokens):
    role, database = f"job_{tokens['name']}_role", f"job_{tokens['name']}_db"
    user, password, path, host = (urllib.parse.quote(value, safe="") for value in (role, tokens["password"], database, cluster["socket"]))
    target = f"postgresql://{user}:{password}@/{path}?host={host}&port=5432"
    fixture = {"database": database, "role": role, "directory": f"{cluster['directory']}/job-{tokens['directory']}", "target": target}
    return {"step": "make_job_directory", "statement": None, "cluster": cluster, "fixture": fixture, "password": tokens["password"], "removing": False, "failed": False, "succeeded": False}


# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_fixture_prepare -> feature=specs/features/honest-mutation.feature::advance_fixture_prepare asks the six setup statements in order -> test=python/honest-mutation/conformance/probe_advance_fixture_prepare_asks_the_six_setup_statements_in_order.py::probe_advance_fixture_prepare_asks_the_six_setup_statements_in_order
# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_fixture_prepare -> feature=specs/features/honest-mutation.feature::advance_fixture_prepare removes what it made when a statement fails -> test=python/honest-mutation/conformance/probe_advance_fixture_prepare_removes_what_it_made_when_a_statement_fa.py::probe_advance_fixture_prepare_removes_what_it_made_when_a_statement_fa
# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_fixture_prepare -> feature=specs/features/honest-mutation.feature::advance_fixture_prepare stops when the job directory is not made -> test=python/honest-mutation/conformance/probe_advance_fixture_prepare_stops_when_the_job_directory_is_not_made.py::probe_advance_fixture_prepare_stops_when_the_job_directory_is_not_made
# hd: advance_fixture_prepare
def advance_fixture_prepare(progress, answer):
    match (progress["removing"], progress["step"], answer["succeeded"]):
        case (True, _, _):
            removal = advance_fixture_remove(progress, answer)
            match removal["step"]:
                case None:
                    return {**removal, "failed": True, "succeeded": False}
            return removal
        case (False, "make_job_directory", False):
            return {**progress, "step": None, "password": None, "failed": True}
        case (False, "make_job_directory", True):
            return {**progress, "step": "run_job_statement", "statement": "create_role"}
        case (False, _, False):
            return begin_fixture_remove(progress["cluster"], progress["fixture"])
    match progress["statement"]:
        case "open_database":
            return {**progress, "step": None, "statement": None, "password": None, "succeeded": True}
    following = {"create_role": "create_database", "create_database": "revoke_connect", "revoke_connect": "grant_connect", "grant_connect": "own_schema", "own_schema": "open_database"}[progress["statement"]]
    return {**progress, "statement": following, "password": None}


# inherits: hd=python/honest-mutation/honest-mutation.hd::abandon_fixture_prepare -> feature=specs/features/honest-mutation.feature::abandon_fixture_prepare removes an unfinished preparation -> test=python/honest-mutation/conformance/probe_abandon_fixture_prepare_removes_an_unfinished_preparation.py::probe_abandon_fixture_prepare_removes_an_unfinished_preparation
# hd: abandon_fixture_prepare
def abandon_fixture_prepare(progress):
    match progress["removing"]:
        case True:
            return progress
    return begin_fixture_remove(progress["cluster"], progress["fixture"])


# inherits: hd=python/honest-mutation/honest-mutation.hd::begin_fixture_remove -> feature=specs/features/honest-mutation.feature::begin_fixture_remove begins with the database drop -> test=python/honest-mutation/conformance/probe_begin_fixture_remove_begins_with_the_database_drop.py::probe_begin_fixture_remove_begins_with_the_database_drop
# hd: begin_fixture_remove
def begin_fixture_remove(cluster, fixture):
    return {"step": "run_job_statement", "statement": "drop_database", "cluster": cluster, "fixture": fixture, "password": None, "removing": True, "failed": False, "succeeded": False}


# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_fixture_remove -> feature=specs/features/honest-mutation.feature::advance_fixture_remove asks all three removals and succeeds only when all did -> test=python/honest-mutation/conformance/probe_advance_fixture_remove_asks_all_three_removals_and_succeeds_onl.py::probe_advance_fixture_remove_asks_all_three_removals_and_succeeds_onl
# hd: advance_fixture_remove
def advance_fixture_remove(progress, answer):
    failed = progress["failed"] or not answer["succeeded"]
    match (progress["step"], progress["statement"]):
        case ("run_job_statement", "drop_database"):
            return {**progress, "statement": "drop_role", "failed": failed}
        case ("run_job_statement", "drop_role"):
            return {**progress, "step": "remove_job_directory", "statement": None, "failed": failed}
    return {**progress, "step": None, "failed": failed, "succeeded": not failed}


# inherits: hd=python/honest-mutation/honest-mutation.hd::make_base -> feature=specs/features/honest-mutation.feature::make_base creates an absent base and leaves an existing mode -> test=python/honest-mutation/conformance/probe_make_base_creates_an_absent_base_and_leaves_an_exi.py::probe_make_base_creates_an_absent_base_and_leaves_an_exi
# hd: make_base
def make_base(base):
    try:
        with contextlib.suppress(FileExistsError):
            os.mkdir(base, 0o700)
            os.chmod(base, 0o700)
    except OSError:
        return False
    return os.path.lexists(base)


# inherits: hd=python/honest-mutation/honest-mutation.hd::write_owner_record -> feature=specs/features/honest-mutation.feature::write_owner_record puts the record in place through a draft -> test=python/honest-mutation/conformance/probe_write_owner_record_puts_the_record_in_place_through_a_draft.py::probe_write_owner_record_puts_the_record_in_place_through_a_draft
# inherits: hd=python/honest-mutation/honest-mutation.hd::write_owner_record -> feature=specs/features/honest-mutation.feature::write_owner_record removes only its draft when it fails -> test=python/honest-mutation/conformance/probe_write_owner_record_removes_only_its_draft_when_it_fails.py::probe_write_owner_record_removes_only_its_draft_when_it_fails
# hd: write_owner_record
def write_owner_record(cluster, pid, started):
    record, draft = f"{cluster['directory']}.owner", f"{cluster['directory']}.owner.tmp"
    try:
        handle = open(draft, "x", encoding="utf-8")
    except OSError:
        return False
    # The draft is this card's own from here, so only now may it be removed.
    renamed = False
    try:
        with handle:
            os.chmod(draft, 0o600)
            json.dump({"pid": pid, "started": started, "directory": cluster["directory"]}, handle)
        os.rename(draft, record)
        renamed = True
    except OSError:
        renamed = False
    finally:
        match renamed:
            case False:
                with contextlib.suppress(OSError):
                    os.unlink(draft)
    return renamed


# inherits: hd=python/honest-mutation/honest-mutation.hd::make_run_directories -> feature=specs/features/honest-mutation.feature::make_run_directories makes the run and socket directories with mode 0700 -> test=python/honest-mutation/conformance/probe_make_run_directories_makes_the_run_and_socket_directories_wit.py::probe_make_run_directories_makes_the_run_and_socket_directories_wit
# inherits: hd=python/honest-mutation/honest-mutation.hd::make_run_directories -> feature=specs/features/honest-mutation.feature::make_run_directories records the identity of the directory it made -> test=python/honest-mutation/conformance/probe_make_run_directories_records_the_identity.py::probe_make_run_directories_records_the_identity
# hd: make_run_directories
def make_run_directories(cluster):
    directory, record = cluster["directory"], f"{cluster['directory']}.owner"
    draft = f"{record}.tmp"
    try:
        os.mkdir(directory, 0o700)
        os.chmod(directory, 0o700)
        made = os.lstat(directory)
        with open(record, encoding="utf-8") as handle:
            held = json.load(handle)
        handle = open(draft, "x", encoding="utf-8")
    except (OSError, ValueError):
        return False
    # The draft is this card's own from here, so only now may it be removed.
    try:
        with handle:
            os.chmod(draft, 0o600)
            json.dump({**held, "identity": f"{made.st_dev}:{made.st_ino}"}, handle)
        os.rename(draft, record)
        os.mkdir(cluster["socket"], 0o700)
        os.chmod(cluster["socket"], 0o700)
    except OSError:
        with contextlib.suppress(OSError):
            os.unlink(draft)
        return False
    return True


# inherits: hd=python/honest-mutation/honest-mutation.hd::write_password_file -> feature=specs/features/honest-mutation.feature::write_password_file writes the password to a new private file -> test=python/honest-mutation/conformance/probe_write_password_file_writes_the_password_to_a_new_private_fil.py::probe_write_password_file_writes_the_password_to_a_new_private_fil
# hd: write_password_file
def write_password_file(cluster):
    path = os.path.join(cluster["directory"], "password")
    try:
        with open(path, "x", encoding="utf-8") as handle:
            os.chmod(path, 0o600)
            handle.write(cluster["admin_password"])
    except OSError:
        return False
    return True


# inherits: hd=python/honest-mutation/honest-mutation.hd::remove_password_file -> feature=specs/features/honest-mutation.feature::remove_password_file removes the password file -> test=python/honest-mutation/conformance/probe_remove_password_file_removes_the_password_file.py::probe_remove_password_file_removes_the_password_file
# hd: remove_password_file
def remove_password_file(cluster):
    try:
        os.unlink(os.path.join(cluster["directory"], "password"))
    except OSError:
        return False
    return True


# inherits: hd=python/honest-mutation/honest-mutation.hd::run_initdb -> feature=specs/features/honest-mutation.feature::run_initdb ends initdb at its bound -> test=python/honest-mutation/conformance/probe_run_initdb_ends_initdb_at_its_bound.py::probe_run_initdb_ends_initdb_at_its_bound
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_initdb -> feature=specs/features/honest-mutation.feature::run_initdb runs initdb with the declared arguments -> test=python/honest-mutation/conformance/probe_run_initdb_runs_initdb_with_the_declared_arguments.py::probe_run_initdb_runs_initdb_with_the_declared_arguments
# hd: run_initdb
def run_initdb(cluster):
    directory = cluster["directory"]
    command = [os.path.join(cluster["binaries"], "initdb"), "-D", os.path.join(directory, "data"), "--no-locale", "--encoding=UTF8", "-A", "scram-sha-256", "-U", "postgres", f"--pwfile={os.path.join(directory, 'password')}"]
    try:
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, umask=0o077)
    except OSError:
        return False
    try:
        process.communicate(timeout=60)
    except subprocess.TimeoutExpired:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
        process.wait()
        return False
    return process.returncode == 0


# inherits: hd=python/honest-mutation/honest-mutation.hd::append_config -> feature=specs/features/honest-mutation.feature::append_config keeps a failed role statement out of the server log -> test=python/mutate_report_run_conformance/probe_append_config_keeps_a_failed_role_statement_out_of_the.py::probe_append_config_keeps_a_failed_role_statement_out_of_the
# inherits: hd=python/honest-mutation/honest-mutation.hd::append_config -> feature=specs/features/honest-mutation.feature::append_config writes the private socket settings and the parent reserve -> test=python/honest-mutation/conformance/probe_append_config_writes_the_private_socket_settings_and_t.py::probe_append_config_writes_the_private_socket_settings_and_t
# hd: append_config
def append_config(cluster, workers):
    data = os.path.join(cluster["directory"], "data")
    lines = (
        "listen_addresses=''",
        "port=5432",
        f"unix_socket_directories='{cluster['socket']}'",
        "unix_socket_permissions=0700",
        f"max_connections={workers * cluster['connections_per_job'] + 3}",
        "superuser_reserved_connections=3",
        "log_statement='none'",
        "log_min_error_statement='panic'",
        "log_min_duration_statement=-1",
        "log_min_duration_sample=-1",
        "log_transaction_sample_rate=0",
    )
    try:
        os.chmod(data, 0o700)
        with open(os.path.join(data, "postgresql.conf"), "a", encoding="utf-8") as handle:
            handle.write("".join(f"\n{line}" for line in lines) + "\n")
    except OSError:
        return False
    return True


# inherits: hd=python/honest-mutation/honest-mutation.hd::start_server -> feature=specs/features/honest-mutation.feature::start_server runs pg_ctl start under its bound -> test=python/honest-mutation/conformance/probe_start_server_runs_pg_ctl_start_under_its_bound.py::probe_start_server_runs_pg_ctl_start_under_its_bound
# hd: start_server
def start_server(cluster):
    directory = cluster["directory"]
    command = [os.path.join(cluster["binaries"], "pg_ctl"), "-D", os.path.join(directory, "data"), "-l", os.path.join(directory, "log"), "-w", "-t", "30", "start"]
    try:
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, umask=0o077)
    except OSError:
        return False
    try:
        process.communicate(timeout=40)
    except subprocess.TimeoutExpired:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
        process.wait()
        return False
    return process.returncode == 0


# inherits: hd=python/honest-mutation/honest-mutation.hd::run_cluster_revoke -> feature=specs/features/honest-mutation.feature::run_cluster_revoke on a live cluster leaves password authentication in force -> test=python/mutate_report_run_conformance/probe_run_cluster_revoke_on_a_live_cluster_leaves_password_authen.py::probe_run_cluster_revoke_on_a_live_cluster_leaves_password_authen
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_cluster_revoke -> feature=specs/features/honest-mutation.feature::run_cluster_revoke revokes CONNECT from PUBLIC in a bounded psql -> test=python/honest-mutation/conformance/probe_run_cluster_revoke_revokes_connect_from_public_in_a_bounded.py::probe_run_cluster_revoke_revokes_connect_from_public_in_a_bounded
# hd: run_cluster_revoke
def run_cluster_revoke(cluster, catalog):
    command = [os.path.join(cluster["binaries"], "psql"), "-X", "-q", "-w", "-v", "ON_ERROR_STOP=1", "-h", cluster["socket"], "-p", "5432", "-U", "postgres", "-d", "postgres", "-f", "-"]
    environment = dict(filter(lambda row: not row[0].startswith("PG"), os.environ.items())) | {"PGPASSWORD": cluster["admin_password"]}
    try:
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, env=environment, text=True, umask=0o077)
    except OSError:
        return False
    try:
        process.communicate(f"REVOKE CONNECT ON DATABASE {catalog} FROM PUBLIC;\n", timeout=30)
    except subprocess.TimeoutExpired:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
        process.wait()
        return False
    return process.returncode == 0


# inherits: hd=python/honest-mutation/honest-mutation.hd::run_job_statement -> feature=specs/features/honest-mutation.feature::run_job_statement drops a database with a session open and the role with its settings -> test=python/mutate_report_run_conformance/probe_run_job_statement_drops_a_database_with_a_session_open_and.py::probe_run_job_statement_drops_a_database_with_a_session_open_and
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_job_statement -> feature=specs/features/honest-mutation.feature::run_job_statement gives the job role a connection limit it cannot raise or pass -> test=python/mutate_report_run_conformance/probe_run_job_statement_gives_the_job_role_a_connection_limit_it.py::probe_run_job_statement_gives_the_job_role_a_connection_limit_it
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_job_statement -> feature=specs/features/honest-mutation.feature::run_job_statement is true only for a psql that exits 0 within its bound -> test=python/honest-mutation/conformance/probe_run_job_statement_is_true_only_for_a_psql_that_exits_0_wit.py::probe_run_job_statement_is_true_only_for_a_psql_that_exits_0_wit
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_job_statement -> feature=specs/features/honest-mutation.feature::run_job_statement keeps another job role out before and after CONNECT is revoked -> test=python/mutate_report_run_conformance/probe_run_job_statement_keeps_another_job_role_out_before_and_af.py::probe_run_job_statement_keeps_another_job_role_out_before_and_af
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_job_statement -> feature=specs/features/honest-mutation.feature::run_job_statement limits what the job role can reach -> test=python/mutate_report_run_conformance/probe_run_job_statement_limits_what_the_job_role_can_reach.py::probe_run_job_statement_limits_what_the_job_role_can_reach
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_job_statement -> feature=specs/features/honest-mutation.feature::run_job_statement writes only the statement its word selects -> test=python/honest-mutation/conformance/probe_run_job_statement_writes_only_the_statement_its_word_selec.py::probe_run_job_statement_writes_only_the_statement_its_word_selec
# hd: run_job_statement
def run_job_statement(cluster, fixture, statement, password):
    role, database = fixture["role"], fixture["database"]
    where = "postgres"
    match statement:
        case "create_role":
            text = f"CREATE ROLE {role} LOGIN PASSWORD '{password}' NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS CONNECTION LIMIT {cluster['connections_per_job']}"
        case "create_database":
            text = f"CREATE DATABASE {database} CONNECTION LIMIT 0"
        case "revoke_connect":
            text = f"REVOKE CONNECT ON DATABASE {database} FROM PUBLIC"
        case "grant_connect":
            text = f"GRANT CONNECT, CREATE ON DATABASE {database} TO {role}"
        case "own_schema":
            where, text = database, f"ALTER SCHEMA public OWNER TO {role}"
        case "open_database":
            text = f"ALTER DATABASE {database} CONNECTION LIMIT -1"
        case "drop_database":
            text = f"DROP DATABASE {database} WITH (FORCE)"
        case "drop_role":
            text = f"DROP ROLE {role}"
    command = [os.path.join(cluster["binaries"], "psql"), "-X", "-q", "-w", "-v", "ON_ERROR_STOP=1", "-h", cluster["socket"], "-p", "5432", "-U", "postgres", "-d", where, "-f", "-"]
    environment = dict(filter(lambda row: not row[0].startswith("PG"), os.environ.items())) | {"PGPASSWORD": cluster["admin_password"]}
    try:
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, env=environment, text=True, umask=0o077)
    except OSError:
        return False
    try:
        process.communicate(f"{text};\n", timeout=30)
    except subprocess.TimeoutExpired:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
        process.wait()
        return False
    return process.returncode == 0


# inherits: hd=python/honest-mutation/honest-mutation.hd::stop_server -> feature=specs/features/honest-mutation.feature::stop_server answers false within the bound when the stop hangs -> test=python/honest-mutation/conformance/probe_stop_server_answers_false_within_the_bound_when_the.py::probe_stop_server_answers_false_within_the_bound_when_the
# inherits: hd=python/honest-mutation/honest-mutation.hd::stop_server -> feature=specs/features/honest-mutation.feature::stop_server stops the server in immediate mode and removes nothing -> test=python/honest-mutation/conformance/probe_stop_server_stops_the_server_in_immediate_mode_and_r.py::probe_stop_server_stops_the_server_in_immediate_mode_and_r
# hd: stop_server
def stop_server(cluster):
    command = [os.path.join(cluster["binaries"], "pg_ctl"), "-D", os.path.join(cluster["directory"], "data"), "-m", "immediate", "-w", "-t", "5", "stop"]
    try:
        process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        return False
    try:
        status = process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
        process.wait()
        return False
    return status == 0


# inherits: hd=python/honest-mutation/honest-mutation.hd::read_run -> feature=specs/features/honest-mutation.feature::read_run answers what is on disk for a run -> test=python/honest-mutation/conformance/probe_read_run_answers_what_is_on_disk.py::probe_read_run_answers_what_is_on_disk
# hd: read_run
def read_run(directory):
    base = os.path.dirname(directory)
    try:
        found = os.lstat(directory)
    except FileNotFoundError:
        entry = {"present": False, "is_directory": False, "owner": None, "identity": None}
    except OSError:
        entry = None
    else:
        entry = {"present": True, "is_directory": stat.S_ISDIR(found.st_mode), "owner": found.st_uid, "identity": f"{found.st_dev}:{found.st_ino}"}
    try:
        above = os.lstat(base)
    except OSError:
        held_base = None
    else:
        held_base = {"is_directory": stat.S_ISDIR(above.st_mode), "owner": above.st_uid, "mode": stat.S_IMODE(above.st_mode)}
    record_present, record = os.path.lexists(f"{directory}.owner"), None
    try:
        with os.fdopen(os.open(f"{directory}.owner", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), encoding="utf-8") as handle:
            held = json.load(handle)
    except (OSError, ValueError):
        held = None
    match held:
        case {"pid": int(pid), "directory": str(named)}:
            record = {"pid": pid, "directory": named, "identity": held.get("identity")}
    try:
        job_entries = list(filter(lambda name: name.startswith("job-"), os.listdir(directory)))
    except FileNotFoundError:
        job_entries = []
    except OSError:
        job_entries = None
    return {"uid": os.geteuid(), "pid": os.getpid(), "parent": read_parent(os.path.dirname(base)), "base": held_base,
            "entry": entry, "record_present": record_present, "record": record, "job_entries": job_entries}


# inherits: hd=python/honest-mutation/honest-mutation.hd::run_located -> feature=specs/features/honest-mutation.feature::run_located names the run folder a process may own -> test=python/honest-mutation/conformance/probe_run_located_names_the_run_folder.py::probe_run_located_names_the_run_folder
# hd: run_located
def run_located(directory, seen):
    base, name = os.path.split(directory)
    named = run_base(os.path.dirname(base), seen["parent"], seen["uid"]) == base and re.fullmatch(f"{seen['pid']}-[0-9a-f]{{8}}", name) is not None
    return named and seen["base"] == {"is_directory": True, "owner": seen["uid"], "mode": 0o700}


# inherits: hd=python/honest-mutation/honest-mutation.hd::own_run -> feature=specs/features/honest-mutation.feature::own_run holds only for the run this process recorded -> test=python/honest-mutation/conformance/probe_own_run_holds_only_for_the_recorded_run.py::probe_own_run_holds_only_for_the_recorded_run
# hd: own_run
def own_run(directory, seen):
    entry, record = seen["entry"], seen["record"]
    match (run_located(directory, seen), entry, record):
        case (True, {"present": True, "is_directory": True}, {}):
            return (entry["owner"], record["pid"], record["directory"], record["identity"]) == (seen["uid"], seen["pid"], directory, entry["identity"])
    return False


# inherits: hd=python/honest-mutation/honest-mutation.hd::removal_verdict -> feature=specs/features/honest-mutation.feature::removal_verdict allows a removal only for the campaign's own unchanged run -> test=python/honest-mutation/conformance/probe_removal_verdict_allows_only_the_own_run.py::probe_removal_verdict_allows_only_the_own_run
# hd: removal_verdict
def removal_verdict(cluster, seen):
    directory, record = cluster["directory"], seen["record"]
    match (own_run(directory, seen), seen["job_entries"]):
        case (True, []):
            return "delete"
    ours = record is not None and (record["pid"], record["directory"]) == (seen["pid"], directory)
    match (run_located(directory, seen), seen["entry"], seen["record_present"], ours):
        case (True, {"present": False}, False, _) | (True, {"present": False}, True, True):
            return "record_only"
    return "refuse"
    entry, record = seen["entry"], seen["record"]
    ours = record is not None and (record["pid"], record["directory"]) == (seen["pid"], directory)
    match (entry["present"], seen["record_present"], ours):
        case (False, False, _) | (False, True, True):
            return "record_only"
        case (True, True, True):
            match (entry["is_directory"], entry["owner"] == seen["uid"], record["identity"] == entry["identity"]):
                case (True, True, True):
                    return "delete"
    return "refuse"


# inherits: hd=python/honest-mutation/honest-mutation.hd::delete_recorded -> feature=specs/features/honest-mutation.feature::delete_recorded removes only the entry with the identity it is given -> test=python/honest-mutation/conformance/probe_delete_recorded_removes_only_the_given_identity.py::probe_delete_recorded_removes_only_the_given_identity
# hd: delete_recorded
def delete_recorded(directory, identity):
    base, name = os.path.split(directory)
    try:
        held = os.open(base, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except OSError:
        return False
    # Every path below is relative to the opened base, so a renamed or replaced base cannot redirect a removal.
    try:
        try:
            found = os.stat(name, dir_fd=held, follow_symlinks=False)
        except FileNotFoundError:
            found = None
        entry = None
        match found:
            case os.stat_result():
                # A link or a file has no identity that a removal may act on.
                entry = (stat.S_ISDIR(found.st_mode), f"{found.st_dev}:{found.st_ino}" == identity)
        match (identity, entry):
            case (None, None):
                pass
            case (str(), (True, True)):
                # What remains on disk decides the answer, so a removal error is read from the entry and not raised.
                with contextlib.suppress(OSError):
                    shutil.rmtree(name, dir_fd=held)
            case _:
                return False
        with contextlib.suppress(FileNotFoundError):
            os.stat(name, dir_fd=held, follow_symlinks=False)
            return False
        with contextlib.suppress(OSError):
            os.unlink(f"{name}.owner", dir_fd=held)
        with contextlib.suppress(FileNotFoundError):
            os.stat(f"{name}.owner", dir_fd=held, follow_symlinks=False)
            return False
        return True
    except OSError:
        return False
    finally:
        os.close(held)


# inherits: hd=python/honest-mutation/honest-mutation.hd::remove_run -> feature=specs/features/honest-mutation.feature::remove_run removes the record only after the directory -> test=python/honest-mutation/conformance/probe_remove_run_removes_the_record_only_after_the_direct.py::probe_remove_run_removes_the_record_only_after_the_direct
# inherits: hd=python/honest-mutation/honest-mutation.hd::remove_run -> feature=specs/features/honest-mutation.feature::remove_run refuses what it cannot prove before it removes anything -> test=python/honest-mutation/conformance/probe_remove_run_refuses_what_it_cannot_prove.py::probe_remove_run_refuses_what_it_cannot_prove
# hd: remove_run
def remove_run(cluster):
    seen = read_run(cluster["directory"])
    match removal_verdict(cluster, seen):
        case "delete":
            return delete_recorded(cluster["directory"], seen["record"]["identity"])
        case "record_only":
            return delete_recorded(cluster["directory"], None)
    return False


# inherits: hd=python/honest-mutation/honest-mutation.hd::make_job_directory -> feature=specs/features/honest-mutation.feature::make_job_directory makes the fixture directory with mode 0700 -> test=python/honest-mutation/conformance/probe_make_job_directory_makes_the_fixture_directory_with_mode_07.py::probe_make_job_directory_makes_the_fixture_directory_with_mode_07
# hd: make_job_directory
def make_job_directory(fixture):
    directory = fixture["directory"]
    try:
        os.mkdir(directory, 0o700)
        os.chmod(directory, 0o700)
        made = os.lstat(directory)
        # Created exclusively, so a record already there is never taken over.
        descriptor = os.open(f"{directory}.owner", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            os.fchmod(descriptor, 0o600)
            json.dump({"directory": directory, "identity": f"{made.st_dev}:{made.st_ino}"}, handle)
    except OSError:
        return False
    return True


# inherits: hd=python/honest-mutation/honest-mutation.hd::read_job -> feature=specs/features/honest-mutation.feature::read_job reads one job entry and its record without changing them -> test=python/honest-mutation/conformance/probe_read_job_reads_one_entry_and_its_record.py::probe_read_job_reads_one_entry_and_its_record
# hd: read_job
def read_job(fixture):
    directory = fixture["directory"]
    try:
        found = os.lstat(directory)
    except FileNotFoundError:
        entry = {"present": False, "is_directory": False, "owner": None, "identity": None}
    except OSError:
        entry = None
    else:
        entry = {"present": True, "is_directory": stat.S_ISDIR(found.st_mode), "owner": found.st_uid, "identity": f"{found.st_dev}:{found.st_ino}"}
    record_present, record = os.path.lexists(f"{directory}.owner"), None
    try:
        with os.fdopen(os.open(f"{directory}.owner", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), encoding="utf-8") as handle:
            held = json.load(handle)
    except (OSError, ValueError):
        held = None
    match held:
        case {"directory": str(named), "identity": str(identity)}:
            record = {"directory": named, "identity": identity}
    return {"entry": entry, "record_present": record_present, "record": record}


# inherits: hd=python/honest-mutation/honest-mutation.hd::job_removal_verdict -> feature=specs/features/honest-mutation.feature::job_removal_verdict allows a removal only for the run's own unchanged job directory -> test=python/honest-mutation/conformance/probe_job_removal_verdict_allows_only_the_own_job.py::probe_job_removal_verdict_allows_only_the_own_job
# hd: job_removal_verdict
def job_removal_verdict(fixture, seen):
    directory, entry, record = fixture["directory"], seen["entry"], seen["record"]
    run, name = os.path.split(directory)
    placed = own_run(run, seen["run"]) and re.fullmatch("job-[0-9a-f]{8}", name) is not None
    ours = record is not None and record["directory"] == directory
    match (placed, entry, seen["record_present"], ours):
        case (True, {"present": False}, False, _) | (True, {"present": False}, True, True):
            return "record_only"
        case (True, {"present": True, "is_directory": True}, True, True):
            match (entry["owner"], entry["identity"]) == (seen["run"]["uid"], record["identity"]):
                case True:
                    return "delete"
    return "refuse"


# inherits: hd=python/honest-mutation/honest-mutation.hd::remove_job_directory -> feature=specs/features/honest-mutation.feature::remove_job_directory removes the fixture tree and nothing else -> test=python/honest-mutation/conformance/probe_remove_job_directory_removes_the_fixture_tree.py::probe_remove_job_directory_removes_the_fixture_tree
# hd: remove_job_directory
def remove_job_directory(fixture):
    seen = {"run": read_run(os.path.dirname(fixture["directory"])), **read_job(fixture)}
    match job_removal_verdict(fixture, seen):
        case "delete":
            return delete_recorded(fixture["directory"], seen["record"]["identity"])
        case "record_only":
            return delete_recorded(fixture["directory"], None)
    return False


# inherits: hd=python/honest-mutation/honest-mutation.hd::print_retained -> feature=specs/features/honest-mutation.feature::print_retained writes the recovery paths to stderr -> test=python/honest-mutation/conformance/probe_print_retained_writes_the_recovery_paths_to_stderr.py::probe_print_retained_writes_the_recovery_paths_to_stderr
# hd: print_retained
def print_retained(cluster):
    directory = cluster["directory"]
    line = f"mutate: PostgreSQL cluster cleanup is incomplete: run directory {directory} and owner record {directory}.owner are kept. Stop any server on {directory}/data, remove the directory, then the record.\n"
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
