"""Unit and real-HTTP/real-git integration tests for mutate_remote.py (100% line & branch coverage)."""

from __future__ import annotations

import http.server
import json
import os
import subprocess
import sys
import threading
from pathlib import Path

import pytest

import mutate_remote


def _run_git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def _make_git_repo(tmp_path: Path, *, with_origin: bool = True, upstream_branch: str | None = None) -> dict:
    origin_dir = tmp_path / "origin.git"
    work_dir = tmp_path / "work"
    work_dir.mkdir(parents=True)
    _run_git(work_dir, "init", "-b", "main")
    _run_git(work_dir, "config", "user.email", "test@example.com")
    _run_git(work_dir, "config", "user.name", "Test User")
    (work_dir / "python").mkdir()
    (work_dir / "python" / "sample.py").write_text("VALUE = 1\n", encoding="utf-8")
    _run_git(work_dir, "add", "python/sample.py")
    _run_git(work_dir, "commit", "-m", "initial")
    main_sha = _run_git(work_dir, "rev-parse", "HEAD")

    if with_origin:
        origin_dir.mkdir()
        _run_git(origin_dir, "init", "--bare")
        _run_git(work_dir, "remote", "add", "origin", str(origin_dir))
        _run_git(work_dir, "push", "-u", "origin", "main")

    base_sha = main_sha
    if with_origin and upstream_branch:
        _run_git(work_dir, "checkout", "-b", upstream_branch)
        (work_dir / "python" / "sample.py").write_text("VALUE = 2\n", encoding="utf-8")
        _run_git(work_dir, "add", "python/sample.py")
        _run_git(work_dir, "commit", "-m", "feature base")
        _run_git(work_dir, "push", "-u", "origin", upstream_branch)
        base_sha = _run_git(work_dir, "rev-parse", "HEAD")

    return {"work_dir": work_dir, "origin_dir": origin_dir, "base_sha": base_sha}


class _FakeRunnerServer:
    """Real local ThreadingHTTPServer speaking the remote mutation runner JSON API."""

    def __init__(self, expected_token: str = "test-secret-token"):
        self.expected_token = expected_token
        self.runs: dict[str, dict] = {}
        self.poll_sequences: dict[str, list[dict]] = {}
        self.post_log: list[dict] = []
        self.get_log: list[str] = []
        self.delete_log: list[str] = []
        self.next_post_status: int = 202
        self.next_post_override: dict | None = None
        self._counter = 0

        parent = self

        class _Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, _format, *_args):
                return

            def _check_auth(self) -> bool:
                auth = self.headers.get("Authorization", "")
                if auth != f"Bearer {parent.expected_token}":
                    self._send_json(401, {"detail": "Invalid bearer token"})
                    return False
                return True

            def _send_json(self, code: int, payload: dict) -> None:
                raw = json.dumps(payload).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_POST(self):
                if not self._check_auth():
                    return
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                parent.post_log.append(body)
                if parent.next_post_status != 202:
                    self._send_json(parent.next_post_status, {"detail": "server error"})
                    return
                if parent.next_post_override is not None:
                    self._send_json(202, parent.next_post_override)
                    return
                parent._counter += 1
                run_id = f"20261217T000000Z-run{parent._counter:04d}"
                created = {
                    "run_id": run_id,
                    "status": "queued",
                    "ref": body["ref"],
                    "targets": body["targets"],
                    "workers": body["workers"],
                }
                if run_id not in parent.runs and run_id not in parent.poll_sequences:
                    parent.runs[run_id] = {
                        "run_id": run_id,
                        "status": "completed",
                        "exit_code": 0,
                        "tree_sha": body.get("_test_tree_sha", "a" * 40),
                        "targets": body["targets"],
                        "summary": {"gate_verdict": "passed", "caught": 5, "total": 5},
                    }
                self._send_json(202, created)

            def do_GET(self):
                if not self._check_auth():
                    return
                parent.get_log.append(self.path)
                prefix = "/runs/"
                if not self.path.startswith(prefix):
                    self._send_json(404, {"detail": "not found"})
                    return
                run_id = self.path[len(prefix):]
                seq = parent.poll_sequences.get(run_id)
                if seq:
                    item = seq.pop(0) if len(seq) > 1 else seq[0]
                    self._send_json(200, item)
                    return
                rec = parent.runs.get(run_id)
                if rec is None:
                    self._send_json(404, {"detail": f"Unknown run_id: {run_id}"})
                    return
                self._send_json(200, rec)

            def do_DELETE(self):
                if not self._check_auth():
                    return
                run_id = self.path.removeprefix("/runs/")
                parent.delete_log.append(run_id)
                self._send_json(200, {"run_id": run_id, "status": "cancelled"})

        self._httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self.url = f"http://127.0.0.1:{self._httpd.server_port}"
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *_exc):
        self._httpd.shutdown()
        self._httpd.server_close()


# ---- Pure unit tests: resolve_backend ----


def test_resolve_backend_defaults_to_local():
    res = mutate_remote.resolve_backend({"backendRaw": "", "url": "", "token": "", "workersRaw": "", "receiptId": ""})
    assert res == {"backend": "local", "url": "", "token": "", "workers": 6, "receiptId": ""}


def test_resolve_backend_explicit_local():
    res = mutate_remote.resolve_backend({"backendRaw": "local", "url": "", "token": "", "workersRaw": "", "receiptId": ""})
    assert res["backend"] == "local"


def test_resolve_backend_unknown_hits_verbose_no_match():
    fault = mutate_remote.resolve_backend({"backendRaw": "mystery_runner", "url": "", "token": "", "workersRaw": "", "receiptId": ""})
    assert fault["is_err"] is True
    assert fault["code"] == "no_match"
    assert fault["function"] == "resolve_backend"
    assert "('local', 'remote_http', 'remote_receipt')" in fault["expected"]
    assert fault["received"] == "mystery_runner"


def test_resolve_backend_remote_http_missing_token_fails_closed():
    fault = mutate_remote.resolve_backend(
        {"backendRaw": "", "url": "https://runner.example.test/", "token": "", "workersRaw": "", "receiptId": ""}
    )
    assert fault["is_err"] is True
    assert fault["code"] == "missing_token"


def test_resolve_backend_remote_http_invalid_url_and_workers_fail_closed():
    bad_url = mutate_remote.resolve_backend(
        {"backendRaw": "remote_http", "url": "ftp://bad.example.test", "token": "tok", "workersRaw": "4", "receiptId": ""}
    )
    assert bad_url["is_err"] is True and bad_url["code"] == "missing_url"

    bad_workers = mutate_remote.resolve_backend(
        {"backendRaw": "remote_http", "url": "https://runner.example.test/", "token": "tok", "workersRaw": "0", "receiptId": ""}
    )
    assert bad_workers["is_err"] is True and bad_workers["code"] == "invalid_workers"


def test_resolve_backend_remote_http_valid():
    res = mutate_remote.resolve_backend(
        {"backendRaw": "", "url": "https://runner.example.test/", "token": "tok", "workersRaw": "4", "receiptId": ""}
    )
    assert res == {
        "backend": "remote_http",
        "url": "https://runner.example.test",
        "token": "tok",
        "workers": 4,
        "receiptId": "",
    }


def test_resolve_backend_remote_receipt_validations_and_valid():
    no_url = mutate_remote.resolve_backend(
        {"backendRaw": "", "url": "", "token": "tok", "workersRaw": "", "receiptId": "run-1"}
    )
    assert no_url["is_err"] is True and no_url["code"] == "missing_url"

    no_tok = mutate_remote.resolve_backend(
        {"backendRaw": "", "url": "https://runner.example.test", "token": "", "workersRaw": "", "receiptId": "run-1"}
    )
    assert no_tok["is_err"] is True and no_tok["code"] == "missing_token"

    no_id = mutate_remote.resolve_backend(
        {"backendRaw": "remote_receipt", "url": "https://runner.example.test", "token": "tok", "workersRaw": "", "receiptId": ""}
    )
    assert no_id["is_err"] is True and no_id["code"] == "missing_receipt_id"

    bad_workers = mutate_remote.resolve_backend(
        {"backendRaw": "remote_receipt", "url": "https://runner.example.test", "token": "tok", "workersRaw": "abc", "receiptId": "run-1"}
    )
    assert bad_workers["is_err"] is True and bad_workers["code"] == "invalid_workers"

    ok = mutate_remote.resolve_backend(
        {"backendRaw": "", "url": "https://runner.example.test/", "token": "tok", "workersRaw": "", "receiptId": "run-1"}
    )
    assert ok == {
        "backend": "remote_receipt",
        "url": "https://runner.example.test",
        "token": "tok",
        "workers": 6,
        "receiptId": "run-1",
    }


# ---- Pure unit tests: verify_receipt_match & build_run_payload ----


def test_verify_receipt_match_passes_on_exact_match_and_legacy_single_target():
    tree = "1" * 40
    receipt = {
        "run_id": "20261217T100000Z-aaaa1111",
        "status": "completed",
        "exit_code": 0,
        "tree_sha": tree,
        "targets": ["utilities:schedules.py", "errors:fault.py"],
        "summary": {"gate_verdict": "passed", "caught": 26, "total": 26},
    }
    ok = mutate_remote.verify_receipt_match(receipt, tree, ["utilities:schedules.py"], "20261217T100000Z-aaaa1111")
    assert ok["exitCode"] == 0
    assert "20261217T100000Z-aaaa1111" in ok["message"]
    assert f"tree {tree[:12]}" in ok["message"]
    assert "26/26 caught" in ok["message"]

    legacy = {
        "run_id": "20261217T100000Z-bbbb2222",
        "status": "completed",
        "exit_code": 0,
        "tree_sha": tree,
        "target": "utilities:schedules.py",
        "summary": {"gate_verdict": "passed", "caught": 10, "total": 10},
    }
    ok_legacy = mutate_remote.verify_receipt_match(legacy, tree, ["utilities:schedules.py"], "20261217T100000Z-bbbb2222")
    assert ok_legacy["exitCode"] == 0


def test_verify_receipt_match_fails_closed_on_all_mismatches():
    tree = "a" * 40
    other_tree = "a" * 39 + "b"

    bad_type = mutate_remote.verify_receipt_match("not-a-dict", tree, ["utilities:schedules.py"], "r1")
    assert bad_type["is_err"] is True and bad_type["code"] == "invalid_receipt"

    not_passed = mutate_remote.verify_receipt_match(
        {"run_id": "r1", "status": "completed", "exit_code": 1, "tree_sha": tree, "targets": ["utilities:schedules.py"], "summary": {"gate_verdict": "failed"}},
        tree,
        ["utilities:schedules.py"],
        "r1",
    )
    assert not_passed["is_err"] is True and not_passed["code"] == "receipt_not_passed"

    wrong_tree = mutate_remote.verify_receipt_match(
        {"run_id": "r1", "status": "completed", "exit_code": 0, "tree_sha": other_tree, "targets": ["utilities:schedules.py"], "summary": {"gate_verdict": "passed"}},
        tree,
        ["utilities:schedules.py"],
        "r1",
    )
    assert wrong_tree["is_err"] is True and wrong_tree["code"] == "tree_sha_mismatch"

    missing_target = mutate_remote.verify_receipt_match(
        {"run_id": "r1", "status": "completed", "exit_code": 0, "tree_sha": tree, "targets": ["utilities:schedules.py"], "summary": {"gate_verdict": "passed"}},
        tree,
        ["utilities:schedules.py", "errors:fault.py"],
        "r1",
    )
    assert missing_target["is_err"] is True and missing_target["code"] == "targets_not_covered"


def test_build_run_payload_valid_and_fail_closed_cases():
    base = "c" * 40
    ok = mutate_remote.build_run_payload(base, ["b:2.py", "a:1.py", "a:1.py"], 6, "diff --git ...", "")
    assert ok == {"ref": base, "targets": ["a:1.py", "b:2.py"], "workers": 6, "patch": "diff --git ..."}

    empty_patch = mutate_remote.build_run_payload(base, ["a:1.py"], 6, "", "")
    assert empty_patch["patch"] is None

    no_targets = mutate_remote.build_run_payload(base, [], 6, "", "")
    assert no_targets["is_err"] is True and no_targets["code"] == "empty_targets"

    no_base = mutate_remote.build_run_payload("", ["a:1.py"], 6, "", "no origin base")
    assert no_base["is_err"] is True and no_base["code"] == "no_origin_base"

    huge_patch = mutate_remote.build_run_payload(base, ["a:1.py"], 6, "x" * (4 * 1024 * 1024 + 1), "")
    assert huge_patch["is_err"] is True and huge_patch["code"] == "patch_too_large"


# ---- Real git & cache tests ----


def test_read_git_state_exact_staged_tree_and_patch_roundtrip(tmp_path, monkeypatch):
    repo = _make_git_repo(tmp_path, with_origin=True)
    work_dir = repo["work_dir"]
    # Stage one change and leave a different unstaged change in working tree
    (work_dir / "python" / "sample.py").write_text("VALUE = 10\n", encoding="utf-8")
    _run_git(work_dir, "add", "python/sample.py")
    (work_dir / "python" / "sample.py").write_text("VALUE = 999\n", encoding="utf-8")

    monkeypatch.chdir(work_dir / "python")
    state = mutate_remote.read_git_state()
    assert state["baseCommit"] == repo["base_sha"]
    assert state["baseError"] == ""
    expected_tree = _run_git(work_dir, "write-tree")
    assert state["treeSha"] == expected_tree

    # Apply the produced patch cleanly on top of baseCommit in a fresh clone and verify EXACT tree_sha match!
    verify_dir = tmp_path / "verify_clone"
    _run_git(tmp_path, "clone", str(repo["origin_dir"]), str(verify_dir))
    patch_file = tmp_path / "staged.patch"
    patch_file.write_text(state["patch"], encoding="utf-8")
    _run_git(verify_dir, "apply", "--index", "--whitespace=nowarn", str(patch_file))
    applied_tree = _run_git(verify_dir, "write-tree")
    assert applied_tree == expected_tree


def test_read_git_state_prefers_origin_upstream_and_handles_missing_origin(tmp_path, monkeypatch):
    repo_up = _make_git_repo(tmp_path / "up", with_origin=True, upstream_branch="feat-topic")
    monkeypatch.chdir(repo_up["work_dir"])
    state_up = mutate_remote.read_git_state()
    assert state_up["baseCommit"] == repo_up["base_sha"]

    repo_no_origin = _make_git_repo(tmp_path / "no_origin", with_origin=False)
    monkeypatch.chdir(repo_no_origin["work_dir"])
    state_no_origin = mutate_remote.read_git_state()
    assert len(state_no_origin["treeSha"]) == 40
    assert state_no_origin["baseCommit"] == ""
    assert "No commit reachable on origin" in state_no_origin["baseError"]


def test_read_git_state_error_paths(monkeypatch):
    monkeypatch.setattr(mutate_remote, "_git_cmd", lambda _args: (_ for _ in ()).throw(OSError("no git")))
    fault_os = mutate_remote.read_git_state()
    assert fault_os["is_err"] is True and fault_os["code"] == "git_error"

    monkeypatch.setattr(mutate_remote, "_git_cmd", lambda _args: {"rc": 1, "stdout": "", "stderr": "not a git repo"})
    fault_wt = mutate_remote.read_git_state()
    assert fault_wt["is_err"] is True and fault_wt["code"] == "git_write_tree_failed"

    monkeypatch.setattr(mutate_remote, "_git_cmd", lambda args: {"rc": 1, "stdout": "", "stderr": "bad diff"} if args[0] == "diff" else {"rc": 0, "stdout": "d" * 40, "stderr": ""})
    monkeypatch.setattr(mutate_remote, "_resolve_origin_base", lambda: {"baseCommit": "e" * 40, "baseError": ""})
    fault_diff = mutate_remote.read_git_state()
    assert fault_diff["is_err"] is True and fault_diff["code"] == "git_diff_failed"


def test_cache_read_write_and_error_handling(tmp_path, monkeypatch):
    monkeypatch.setattr(mutate_remote.Path, "home", classmethod(lambda cls: tmp_path))
    tree = "f" * 40
    assert mutate_remote.read_cached_receipt_id(tree) == {"runId": ""}

    assert mutate_remote._write_cached_receipt(tree, "run-cached-1", ["utilities:schedules.py"]) is True
    assert mutate_remote.read_cached_receipt_id(tree) == {"runId": "run-cached-1"}

    # Corrupt JSON returns empty miss
    mutate_remote._cache_file(tree).write_text("{broken json", encoding="utf-8")
    assert mutate_remote.read_cached_receipt_id(tree) == {"runId": ""}

    # Unwritable cache path returns False
    blocker = tmp_path / "blocker_file"
    blocker.write_text("not a dir", encoding="utf-8")
    monkeypatch.setattr(mutate_remote, "_cache_dir", lambda: blocker / "sub")
    assert mutate_remote._write_cached_receipt(tree, "run-2", ["utilities:schedules.py"]) is False


# ---- Real HTTP server integration tests ----


def test_remote_http_fresh_submit_then_instant_cache_hit(tmp_path, monkeypatch):
    repo = _make_git_repo(tmp_path / "repo", with_origin=True)
    work_dir = repo["work_dir"]
    (work_dir / "python" / "sample.py").write_text("VALUE = 42\n", encoding="utf-8")
    _run_git(work_dir, "add", "python/sample.py")
    staged_tree = _run_git(work_dir, "write-tree")

    monkeypatch.chdir(work_dir)
    monkeypatch.setattr(mutate_remote.Path, "home", classmethod(lambda cls: tmp_path / "home"))
    monkeypatch.setattr(mutate_remote, "_POLL_INTERVAL_SECONDS", 0.0)

    with _FakeRunnerServer("secret-tok") as srv:
        run_id = "20261217T000000Z-run0001"
        srv.poll_sequences[run_id] = [
            {"run_id": run_id, "status": "queued", "tree_sha": None, "targets": ["utilities:schedules.py"]},
            {"run_id": run_id, "status": "running", "tree_sha": staged_tree, "targets": ["utilities:schedules.py"]},
            {
                "run_id": run_id,
                "status": "completed",
                "exit_code": 0,
                "tree_sha": staged_tree,
                "targets": ["utilities:schedules.py"],
                "summary": {"gate_verdict": "passed", "caught": 12, "total": 12},
            },
        ]
        monkeypatch.setenv("HONEST_MUTATION_URL", srv.url)
        monkeypatch.setenv("HONEST_MUTATION_TOKEN", "secret-tok")
        monkeypatch.delenv("HONEST_MUTATION_BACKEND", raising=False)
        monkeypatch.delenv("HONEST_MUTATION_RECEIPT_ID", raising=False)

        # 1st call: fresh POST /runs + poll + tree_sha verify + cache write
        first = mutate_remote.run_cli(["utilities:schedules.py"])
        assert first["exitCode"] == 0
        assert first["runId"] == run_id
        assert first["treeSha"] == staged_tree
        assert len(srv.post_log) == 1
        assert srv.post_log[0]["ref"] == repo["base_sha"]
        assert srv.post_log[0]["targets"] == ["utilities:schedules.py"]
        assert "VALUE = 42" in srv.post_log[0]["patch"]

        # 2nd call: instant verified cache hit (ZERO new POSTs!)
        second = mutate_remote.run_cli(["utilities:schedules.py"])
        assert second["exitCode"] == 0
        assert second["runId"] == run_id
        assert len(srv.post_log) == 1

        # 3rd call with extra uncovered target -> cached receipt fails target check, submits fresh run!
        run_id_2 = "20261217T000000Z-run0002"
        srv.runs[run_id_2] = {
            "run_id": run_id_2,
            "status": "completed",
            "exit_code": 0,
            "tree_sha": staged_tree,
            "targets": ["errors:fault.py", "utilities:schedules.py"],
            "summary": {"gate_verdict": "passed", "caught": 20, "total": 20},
        }
        third = mutate_remote.run_cli(["utilities:schedules.py", "errors:fault.py"])
        assert third["exitCode"] == 0
        assert third["runId"] == run_id_2
        assert len(srv.post_log) == 2


def test_remote_receipt_explicit_pass_and_fail_closed(tmp_path, monkeypatch):
    repo = _make_git_repo(tmp_path / "repo", with_origin=True)
    work_dir = repo["work_dir"]
    staged_tree = _run_git(work_dir, "write-tree")
    monkeypatch.chdir(work_dir)
    monkeypatch.setattr(mutate_remote.Path, "home", classmethod(lambda cls: tmp_path / "home"))

    with _FakeRunnerServer("secret-tok") as srv:
        srv.runs["rcpt-ok"] = {
            "run_id": "rcpt-ok",
            "status": "completed",
            "exit_code": 0,
            "tree_sha": staged_tree,
            "targets": ["utilities:schedules.py"],
            "summary": {"gate_verdict": "passed", "caught": 7, "total": 7},
        }
        srv.runs["rcpt-stale"] = {
            "run_id": "rcpt-stale",
            "status": "completed",
            "exit_code": 0,
            "tree_sha": "0" * 40,
            "targets": ["utilities:schedules.py"],
            "summary": {"gate_verdict": "passed", "caught": 7, "total": 7},
        }
        monkeypatch.setenv("HONEST_MUTATION_URL", srv.url)
        monkeypatch.setenv("HONEST_MUTATION_TOKEN", "secret-tok")
        monkeypatch.delenv("HONEST_MUTATION_BACKEND", raising=False)

        monkeypatch.setenv("HONEST_MUTATION_RECEIPT_ID", "rcpt-ok")
        ok = mutate_remote.run_cli(["utilities:schedules.py"])
        assert ok["exitCode"] == 0
        assert len(srv.post_log) == 0

        # Explicit mismatched receipt fails closed (never submits POST!)
        monkeypatch.setenv("HONEST_MUTATION_RECEIPT_ID", "rcpt-stale")
        stale = mutate_remote.run_cli(["utilities:schedules.py"])
        assert stale["is_err"] is True and stale["code"] == "tree_sha_mismatch"
        assert len(srv.post_log) == 0

        # Explicit unknown receipt (HTTP 404) fails closed
        monkeypatch.setenv("HONEST_MUTATION_RECEIPT_ID", "rcpt-missing")
        missing = mutate_remote.run_cli(["utilities:schedules.py"])
        assert missing["is_err"] is True and missing["code"] == "http_error"


def test_remote_http_failure_diagnostics_cancel_timeout_and_errors(tmp_path, monkeypatch):
    repo = _make_git_repo(tmp_path / "repo", with_origin=True)
    work_dir = repo["work_dir"]
    staged_tree = _run_git(work_dir, "write-tree")
    monkeypatch.chdir(work_dir)
    monkeypatch.setattr(mutate_remote.Path, "home", classmethod(lambda cls: tmp_path / "home"))
    monkeypatch.setattr(mutate_remote, "_POLL_INTERVAL_SECONDS", 0.0)

    with _FakeRunnerServer("secret-tok") as srv:
        monkeypatch.setenv("HONEST_MUTATION_URL", srv.url)
        monkeypatch.setenv("HONEST_MUTATION_TOKEN", "secret-tok")
        monkeypatch.delenv("HONEST_MUTATION_BACKEND", raising=False)
        monkeypatch.delenv("HONEST_MUTATION_RECEIPT_ID", raising=False)

        # Remote gate failed -> prints diagnostics and fails closed without caching
        srv.runs["20261217T000000Z-run0001"] = {
            "run_id": "20261217T000000Z-run0001",
            "status": "completed",
            "exit_code": 1,
            "tree_sha": staged_tree,
            "targets": ["utilities:schedules.py"],
            "error": "survivor found",
            "log_tail": "SURVIVED line 1",
            "summary": {"gate_verdict": "failed", "caught": 4, "total": 5},
        }
        failed = mutate_remote.run_cli(["utilities:schedules.py"])
        assert failed["is_err"] is True and failed["code"] == "receipt_not_passed"
        assert mutate_remote.read_cached_receipt_id(staged_tree) == {"runId": ""}

        # Missing run_id in POST response
        srv.next_post_override = {"status": "queued"}
        no_rid = mutate_remote.run_cli(["utilities:schedules.py"])
        assert no_rid["is_err"] is True and no_rid["code"] == "missing_run_id"
        srv.next_post_override = None

        # HTTP 500 on POST
        srv.next_post_status = 500
        err_500 = mutate_remote.run_cli(["utilities:schedules.py"])
        assert err_500["is_err"] is True and err_500["code"] == "http_error"
        srv.next_post_status = 202

        # Poll timeout
        monkeypatch.setattr(mutate_remote, "_MAX_POLL_STEPS", 2)
        srv.poll_sequences["20261217T000000Z-run0002"] = [
            {"run_id": "20261217T000000Z-run0002", "status": "running"}
        ]
        timed_out = mutate_remote.run_cli(["utilities:schedules.py"])
        assert timed_out["is_err"] is True and timed_out["code"] == "poll_timeout"

        # KeyboardInterrupt during poll sends DELETE /runs/{id}
        def _interrupt(_secs):
            raise KeyboardInterrupt()

        monkeypatch.setattr(mutate_remote.time, "sleep", _interrupt)
        srv.poll_sequences["20261217T000000Z-run0003"] = [
            {"run_id": "20261217T000000Z-run0003", "status": "running"}
        ]
        cancelled = mutate_remote.run_cli(["utilities:schedules.py"])
        assert cancelled["is_err"] is True and cancelled["code"] == "cancelled"
        assert "20261217T000000Z-run0003" in srv.delete_log

        # Poll HTTP error propagates cleanly
        monkeypatch.setattr(mutate_remote, "_MAX_POLL_STEPS", 5)
        monkeypatch.setattr(mutate_remote.time, "sleep", lambda _s: None)
        orig_http = mutate_remote._http_json
        monkeypatch.setattr(
            mutate_remote,
            "_http_json",
            lambda u, t, m, b: orig_http(u, t, m, b) if m == "POST" else mutate_remote._fault("_http_json", "network_error", "ok", "boom", "retry"),
        )
        poll_err = mutate_remote.run_cli(["utilities:schedules.py"])
        assert poll_err["is_err"] is True and poll_err["code"] == "network_error"

    # Unreachable URL hits real _http_json URLError handler
    net_fault = orig_http("http://127.0.0.1:1/runs/x", "tok", "GET", None)
    assert net_fault["is_err"] is True and net_fault["code"] == "network_error"


def test_local_backend_dispatch_no_match_and_cli_main(monkeypatch):
    # Direct _dispatch_backend unknown key hits _no_match_backend
    unknown = mutate_remote._dispatch_backend("not_in_table", {})
    assert unknown["is_err"] is True and unknown["code"] == "no_match"
    assert unknown["function"] == "orchestrate_mutation"

    # Payload fault propagated when cache misses
    bad_payload_ctx = {
        "backend": "remote_http",
        "url": "http://127.0.0.1:1",
        "token": "tok",
        "targets": ["utilities:schedules.py"],
        "treeSha": "a" * 40,
        "cachedRunId": "",
        "payload": mutate_remote._fault("build_run_payload", "no_origin_base", "base", "none", "fetch"),
    }
    assert mutate_remote.run_remote_http(bad_payload_ctx)["code"] == "no_origin_base"

    # run_local pass and fail
    monkeypatch.setattr(mutate_remote.subprocess, "run", lambda *a, **k: type("P", (), {"returncode": 0})())
    monkeypatch.delenv("HONEST_MUTATION_BACKEND", raising=False)
    monkeypatch.delenv("HONEST_MUTATION_URL", raising=False)
    monkeypatch.delenv("HONEST_MUTATION_RECEIPT_ID", raising=False)
    assert mutate_remote.run_cli(["utilities:schedules.py"])["exitCode"] == 0

    monkeypatch.setattr(mutate_remote.subprocess, "run", lambda *a, **k: type("P", (), {"returncode": 1})())
    local_fail = mutate_remote.run_cli(["utilities:schedules.py"])
    assert local_fail["is_err"] is True and local_fail["code"] == "local_mutation_failed"

    # orchestrate_mutation propagates env fault and git fault
    monkeypatch.setenv("HONEST_MUTATION_BACKEND", "invalid_xyz")
    assert mutate_remote.orchestrate_mutation(["utilities:schedules.py"])["code"] == "no_match"

    monkeypatch.setenv("HONEST_MUTATION_BACKEND", "remote_http")
    monkeypatch.setenv("HONEST_MUTATION_URL", "https://runner.example.test")
    monkeypatch.setenv("HONEST_MUTATION_TOKEN", "tok")
    monkeypatch.setattr(mutate_remote, "read_git_state", lambda: mutate_remote._fault("read_git_state", "git_error", "git", "err", "fix"))
    assert mutate_remote.orchestrate_mutation(["utilities:schedules.py"])["code"] == "git_error"

    # _cli_main exit 0 and exit 1
    monkeypatch.setattr(sys, "argv", ["mutate_remote.py", "utilities:schedules.py"])
    monkeypatch.setattr(mutate_remote, "run_cli", lambda _t: {"exitCode": 0, "message": "ok", "runId": "", "treeSha": ""})
    with pytest.raises(SystemExit) as ok_exit:
        mutate_remote._cli_main()
    assert ok_exit.value.code == 0

    monkeypatch.setattr(mutate_remote, "run_cli", lambda _t: mutate_remote._fault("run_cli", "bad", "x", "y", "fix"))
    with pytest.raises(SystemExit) as err_exit:
        mutate_remote._cli_main()
    assert err_exit.value.code == 1
