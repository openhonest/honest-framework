"""mutate_remote — generic env-driven staged mutation offload and tree-SHA receipt verification.

Declared in mutate_remote.spec.json -> mutate_remote.hd.
Zero third-party dependencies (Python 3 stdlib only). Pure Honest Code:
closed polymorphic dispatch table MUTATION_BACKENDS, explicit verbose no_match Fault,
zero silent fallbacks, zero match/case, zero imperative if/for/while.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

_PICK_TABLE = {
    True: lambda when_true, when_false: when_true,
    False: lambda when_true, when_false: when_false,
}

_TREE_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
_MAX_PATCH_BYTES = 4 * 1024 * 1024  # 4 MiB
_DEFAULT_WORKERS = 6
_POLL_INTERVAL_SECONDS = 5.0
_MAX_POLL_STEPS = 720  # 1 hour at 5s intervals
_HTTP_TIMEOUT_SECONDS = 30
_TERMINAL_STATUSES = frozenset({"completed", "failed", "cancelled"})
_BACKEND_KEYS = ("local", "remote_http", "remote_receipt")
_PYTHON_DIR = Path(__file__).resolve().parent


def _pick(flag, when_true, when_false):
    return _PICK_TABLE[bool(flag)](when_true, when_false)()


def _choose(flag, when_true, when_false):
    return _PICK_TABLE[bool(flag)](when_true, when_false)


def _fault(fn_name, code, expected, received, what_to_do):
    what_went_wrong = f"{fn_name}: expected {expected}, received {received!r}"
    return {
        "is_err": True,
        "code": code,
        "message": what_went_wrong,
        "whatWentWrong": what_went_wrong,
        "whatToDoInstead": what_to_do,
        "function": fn_name,
        "expected": expected,
        "received": received,
    }


def _no_match_backend(fn_name, received):
    return _fault(
        fn_name,
        "no_match",
        f"one of {_BACKEND_KEYS!r}",
        received,
        f"Set HONEST_MUTATION_BACKEND to one of {_BACKEND_KEYS!r} or leave it unset.",
    )


def _is_fault(value):
    return bool(isinstance(value, dict) and value.get("is_err") is True)


def _cache_dir():
    return Path.home() / ".cache" / "honest-mutation" / "receipts"


def _cache_file(tree_sha):
    return _cache_dir() / f"{tree_sha}.json"


def _parse_workers(workers_raw):
    raw = str(workers_raw or "").strip()
    is_default = raw == ""
    is_valid_digits = raw.isdigit() and int(raw) >= 1
    return _pick(
        is_default,
        lambda: _DEFAULT_WORKERS,
        lambda: _pick(
            is_valid_digits,
            lambda: int(raw),
            lambda: _fault(
                "resolve_backend",
                "invalid_workers",
                "a positive integer for HONEST_MUTATION_WORKERS",
                raw,
                "Set HONEST_MUTATION_WORKERS to a positive integer (e.g. 6) or unset it.",
            ),
        ),
    )


def _validate_url(url):
    cleaned = str(url or "").strip().rstrip("/")
    valid = cleaned.startswith("https://") or cleaned.startswith("http://")
    return _pick(
        valid,
        lambda: cleaned,
        lambda: _fault(
            "resolve_backend",
            "missing_url",
            "an http:// or https:// HONEST_MUTATION_URL",
            cleaned,
            "Export HONEST_MUTATION_URL pointing to your remote mutation runner.",
        ),
    )


def _validate_token(token):
    cleaned = str(token or "").strip()
    return _pick(
        bool(cleaned),
        lambda: cleaned,
        lambda: _fault(
            "resolve_backend",
            "missing_token",
            "non-empty HONEST_MUTATION_TOKEN",
            "<empty>",
            "Export HONEST_MUTATION_TOKEN when using a remote mutation backend.",
        ),
    )


def _validate_local_env(_env_config):
    return {
        "backend": "local",
        "url": "",
        "token": "",
        "workers": _DEFAULT_WORKERS,
        "receiptId": "",
    }


def _validate_remote_http_env(env_config):
    url = _validate_url(env_config.get("url", ""))
    return _pick(
        _is_fault(url),
        lambda: url,
        lambda: _validate_remote_http_token(url, env_config),
    )


def _validate_remote_http_token(url, env_config):
    token = _validate_token(env_config.get("token", ""))
    return _pick(
        _is_fault(token),
        lambda: token,
        lambda: _validate_remote_http_workers(url, token, env_config),
    )


def _validate_remote_http_workers(url, token, env_config):
    workers = _parse_workers(env_config.get("workersRaw", ""))
    return _pick(
        _is_fault(workers),
        lambda: workers,
        lambda: {
            "backend": "remote_http",
            "url": url,
            "token": token,
            "workers": workers,
            "receiptId": "",
        },
    )


def _validate_remote_receipt_env(env_config):
    url = _validate_url(env_config.get("url", ""))
    return _pick(
        _is_fault(url),
        lambda: url,
        lambda: _validate_remote_receipt_token(url, env_config),
    )


def _validate_remote_receipt_token(url, env_config):
    token = _validate_token(env_config.get("token", ""))
    return _pick(
        _is_fault(token),
        lambda: token,
        lambda: _validate_remote_receipt_id(url, token, env_config),
    )


def _validate_remote_receipt_id(url, token, env_config):
    receipt_id = str(env_config.get("receiptId", "") or "").strip()
    return _pick(
        bool(receipt_id),
        lambda: _validate_remote_receipt_workers(url, token, receipt_id, env_config),
        lambda: _fault(
            "resolve_backend",
            "missing_receipt_id",
            "non-empty HONEST_MUTATION_RECEIPT_ID",
            "<empty>",
            "Export HONEST_MUTATION_RECEIPT_ID when using the remote_receipt backend.",
        ),
    )


def _validate_remote_receipt_workers(url, token, receipt_id, env_config):
    workers = _parse_workers(env_config.get("workersRaw", ""))
    return _pick(
        _is_fault(workers),
        lambda: workers,
        lambda: {
            "backend": "remote_receipt",
            "url": url,
            "token": token,
            "workers": workers,
            "receiptId": receipt_id,
        },
    )


_BACKEND_ENV_VALIDATORS = {
    "local": _validate_local_env,
    "remote_http": _validate_remote_http_env,
    "remote_receipt": _validate_remote_receipt_env,
}


# hd: resolve_backend
def resolve_backend(env_config):
    """Resolve closed backend key and validate required env vars with zero silent fallbacks."""
    backend_raw = str(env_config.get("backendRaw", "") or "").strip()
    url_raw = str(env_config.get("url", "") or "").strip()
    receipt_raw = str(env_config.get("receiptId", "") or "").strip()

    inferred = _choose(
        bool(receipt_raw),
        "remote_receipt",
        _choose(bool(url_raw), "remote_http", "local"),
    )
    chosen = _choose(bool(backend_raw), backend_raw, inferred)
    return _pick(
        chosen in _BACKEND_ENV_VALIDATORS,
        lambda: _BACKEND_ENV_VALIDATORS[chosen](env_config),
        lambda: _no_match_backend("resolve_backend", chosen),
    )


def _extract_receipt_targets(receipt):
    raw_targets = receipt.get("targets")
    raw_single = receipt.get("target")
    has_list = isinstance(raw_targets, list) and len(raw_targets) > 0
    return _pick(
        has_list,
        lambda: tuple(map(str, raw_targets)),
        lambda: _choose(isinstance(raw_single, str) and bool(raw_single.strip()), (raw_single.strip(),), ()),
    )


# hd: verify_receipt_match
def verify_receipt_match(receipt, local_tree_sha, requested_targets, run_id):
    """Verify fail-closed that a remote receipt passed on the exact staged tree and targets."""
    is_mapping = isinstance(receipt, dict)
    return _pick(
        is_mapping,
        lambda: _verify_receipt_mapping(receipt, local_tree_sha, requested_targets, run_id),
        lambda: _fault(
            "verify_receipt_match",
            "invalid_receipt",
            "a JSON object from GET /runs/{id}",
            type(receipt).__name__,
            "Verify the remote runner returned valid JSON run metadata.",
        ),
    )


def _verify_receipt_mapping(receipt, local_tree_sha, requested_targets, run_id):
    status = receipt.get("status")
    exit_code = receipt.get("exit_code")
    summary = receipt.get("summary")
    summary_dict = _choose(isinstance(summary, dict), summary, {})
    gate_verdict = summary_dict.get("gate_verdict")
    receipt_tree = receipt.get("tree_sha")
    receipt_targets = _extract_receipt_targets(receipt)
    req_list = sorted(set(map(str, requested_targets)))
    missing_targets = sorted(set(req_list) - set(receipt_targets))
    effective_id = str(receipt.get("run_id") or run_id or "")

    status_ok = status == "completed" and exit_code == 0 and gate_verdict == "passed"
    tree_ok = bool(
        isinstance(receipt_tree, str)
        and _TREE_SHA_RE.match(receipt_tree)
        and receipt_tree == local_tree_sha
    )
    targets_ok = bool(req_list) and len(missing_targets) == 0

    caught = summary_dict.get("caught", 0)
    total = summary_dict.get("total", 0)

    return _pick(
        not status_ok,
        lambda: _fault(
            "verify_receipt_match",
            "receipt_not_passed",
            "status='completed', exit_code=0, summary.gate_verdict='passed'",
            {"run_id": effective_id, "status": status, "exit_code": exit_code, "gate_verdict": gate_verdict},
            "Re-run mutation adequacy after fixing failing or surviving mutants.",
        ),
        lambda: _pick(
            not tree_ok,
            lambda: _fault(
                "verify_receipt_match",
                "tree_sha_mismatch",
                f"tree_sha={local_tree_sha}",
                f"tree_sha={receipt_tree!r} (run_id={effective_id})",
                "Staged tree differs from the receipt; submit a fresh remote mutation run for the current staged tree.",
            ),
            lambda: _pick(
                not targets_ok,
                lambda: _fault(
                    "verify_receipt_match",
                    "targets_not_covered",
                    f"receipt covering {req_list!r}",
                    {"run_id": effective_id, "receipt_targets": list(receipt_targets), "missing": missing_targets},
                    "Submit a remote run that covers all staged targets.",
                ),
                lambda: {
                    "exitCode": 0,
                    "message": (
                        f"mutate-affected: verified matching remote receipt {effective_id} "
                        f"(tree {local_tree_sha[:12]}, {caught}/{total} caught)"
                    ),
                    "runId": effective_id,
                    "treeSha": local_tree_sha,
                },
            ),
        ),
    )


# hd: build_run_payload
def build_run_payload(base_commit, targets, workers, patch, base_error):
    """Validate origin-reachable base commit, targets, and 4 MiB patch cap to build POST /runs body."""
    cleaned_targets = sorted(set(filter(bool, map(lambda t: str(t).strip(), targets))))
    cleaned_base = str(base_commit or "").strip()
    patch_str = str(patch or "")
    patch_bytes = len(patch_str.encode("utf-8"))
    has_base = bool(cleaned_base) and not str(base_error or "").strip()
    has_targets = len(cleaned_targets) > 0
    within_limit = patch_bytes <= _MAX_PATCH_BYTES
    return _pick(
        not has_targets,
        lambda: _fault(
            "build_run_payload",
            "empty_targets",
            "at least one target selector",
            cleaned_targets,
            "Stage at least one module source file before running remote mutation.",
        ),
        lambda: _pick(
            not has_base,
            lambda: _fault(
                "build_run_payload",
                "no_origin_base",
                "an origin-reachable base commit",
                str(base_error or "missing base_commit"),
                "Fetch origin/main or push your base branch to origin, then retry.",
            ),
            lambda: _pick(
                not within_limit,
                lambda: _fault(
                    "build_run_payload",
                    "patch_too_large",
                    f"patch <= {_MAX_PATCH_BYTES} bytes (4 MiB)",
                    f"{patch_bytes} bytes",
                    "Push a WIP branch to origin so the patch delta is smaller, or run mutate.py locally.",
                ),
                lambda: {
                    "ref": cleaned_base,
                    "targets": cleaned_targets,
                    "workers": int(workers),
                    "patch": _choose(patch_str != "", patch_str, None),
                },
            ),
        ),
    )


def _git_cmd(args):
    proc = subprocess.run(
        ["git", *args],
        capture_output=True,
        text=True,
        check=False,
    )
    return {"rc": proc.returncode, "stdout": proc.stdout, "stderr": proc.stderr}


def _origin_reachable(sha):
    res = _git_cmd(["branch", "-r", "--contains", sha])
    lines = tuple(filter(bool, map(str.strip, res["stdout"].splitlines())))
    return res["rc"] == 0 and any(line.startswith("origin/") for line in lines)


def _try_merge_base(ref_name):
    res = _git_cmd(["merge-base", "HEAD", ref_name])
    sha = res["stdout"].strip()
    return _choose(res["rc"] == 0 and _TREE_SHA_RE.match(sha) and _origin_reachable(sha), sha, "")


def _resolve_origin_base():
    upstream = _git_cmd(["rev-parse", "--symbolic-full-name", "--quiet", "@{u}"])
    upstream_ref = upstream["stdout"].strip()
    upstream_on_origin = upstream["rc"] == 0 and upstream_ref.startswith("refs/remotes/origin/")
    candidates = _choose(upstream_on_origin, ("@{u}", "origin/main"), ("origin/main",))
    resolved = next(filter(bool, map(_try_merge_base, candidates)), "")
    return _choose(
        bool(resolved),
        {"baseCommit": resolved, "baseError": ""},
        {"baseCommit": "", "baseError": "No commit reachable on origin (fetch origin/main or push upstream branch)."},
    )


# hd: read_env_config
def read_env_config():
    """Read HONEST_MUTATION_* environment variables without echoing secrets."""
    return {
        "backendRaw": os.environ.get("HONEST_MUTATION_BACKEND", "").strip(),
        "url": os.environ.get("HONEST_MUTATION_URL", "").strip(),
        "token": os.environ.get("HONEST_MUTATION_TOKEN", "").strip(),
        "workersRaw": os.environ.get("HONEST_MUTATION_WORKERS", "").strip(),
        "receiptId": os.environ.get("HONEST_MUTATION_RECEIPT_ID", "").strip(),
    }


# hd: read_git_state
def read_git_state():
    """Compute exact staged git write-tree SHA, origin-reachable base commit, and staged binary diff."""
    try:
        tree_res = _git_cmd(["write-tree"])
    except OSError as exc:
        return _fault("read_git_state", "git_error", "working git executable", str(exc), "Ensure git is installed and run inside the repository.")

    tree_sha = tree_res["stdout"].strip()
    tree_ok = tree_res["rc"] == 0 and bool(_TREE_SHA_RE.match(tree_sha))
    return _pick(
        not tree_ok,
        lambda: _fault(
            "read_git_state",
            "git_write_tree_failed",
            "40-char git write-tree SHA",
            tree_res["stderr"].strip() or tree_sha,
            "Ensure git index is valid and run inside a git worktree.",
        ),
        lambda: _read_git_diff_for_tree(tree_sha),
    )


def _read_git_diff_for_tree(tree_sha):
    base_info = _resolve_origin_base()
    base_commit = base_info["baseCommit"]
    return _pick(
        not base_commit,
        lambda: {
            "treeSha": tree_sha,
            "baseCommit": "",
            "patch": "",
            "baseError": base_info["baseError"],
        },
        lambda: _compute_staged_patch(tree_sha, base_commit),
    )


def _compute_staged_patch(tree_sha, base_commit):
    diff_res = _git_cmd(["diff", "--binary", base_commit, "--cached"])
    return _pick(
        diff_res["rc"] != 0,
        lambda: _fault(
            "read_git_state",
            "git_diff_failed",
            "clean git diff --binary <base> --cached",
            diff_res["stderr"].strip(),
            "Verify the base commit exists locally and retry.",
        ),
        lambda: {
            "treeSha": tree_sha,
            "baseCommit": base_commit,
            "patch": diff_res["stdout"],
            "baseError": "",
        },
    )


# hd: read_cached_receipt_id
def read_cached_receipt_id(tree_sha):
    """Look up previously verified run_id from ~/.cache/honest-mutation/receipts/<tree_sha>.json."""
    path = _cache_file(tree_sha)
    try:
        exists = path.is_file()
        raw = _pick(exists, lambda: path.read_text(encoding="utf-8"), lambda: "")
        data = _pick(bool(raw), lambda: json.loads(raw), lambda: {})
        run_id = _choose(isinstance(data, dict) and isinstance(data.get("run_id"), str), data.get("run_id", "").strip(), "")
        return {"runId": run_id}
    except (OSError, json.JSONDecodeError):
        return {"runId": ""}


def _write_cached_receipt(tree_sha, run_id, targets):
    try:
        cdir = _cache_dir()
        cdir.mkdir(parents=True, exist_ok=True)
        target_path = _cache_file(tree_sha)
        tmp_path = target_path.with_suffix(".tmp")
        tmp_path.write_text(
            json.dumps({"run_id": run_id, "tree_sha": tree_sha, "targets": list(targets)}, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        os.replace(tmp_path, target_path)
    except OSError:
        return False
    return True


def _http_json(url, token, method, body):
    headers = {"Authorization": f"Bearer {token}"}
    encoded = _pick(
        body is not None,
        lambda: json.dumps(body).encode("utf-8"),
        lambda: None,
    )
    full_headers = _choose(
        body is not None,
        {**headers, "Content-Type": "application/json"},
        headers,
    )
    req = urllib.request.Request(url, data=encoded, headers=full_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=_HTTP_TIMEOUT_SECONDS) as resp:
            text = resp.read().decode("utf-8", errors="replace")
            return json.loads(text)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace").strip()
        return _fault(
            "_http_json",
            "http_error",
            f"HTTP 2xx from {method} {url}",
            f"HTTP {exc.code}: {detail[:300]}",
            "Check HONEST_MUTATION_URL, HONEST_MUTATION_TOKEN, and remote runner health.",
        )
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        return _fault(
            "_http_json",
            "network_error",
            f"reachable JSON response from {method} {url}",
            str(exc),
            "Check network connectivity and HONEST_MUTATION_URL.",
        )


def _cancel_remote_run(url, token, run_id):
    sys.stderr.write(f"\nmutate-affected: interrupted — cancelling remote run {run_id}...\n")
    sys.stderr.flush()
    _http_json(f"{url}/runs/{run_id}", token, "DELETE", None)
    return _fault(
        "run_remote_http",
        "cancelled",
        "completed remote mutation run",
        f"interrupted run_id={run_id}",
        "Re-run when ready.",
    )


def _log_poll_status(run_id, meta):
    sys.stderr.write(f"mutate-affected: remote run {run_id} status={meta.get('status')}\n")
    sys.stderr.flush()
    return meta


def _poll_remote_run(url, token, run_id):
    def _step(idx):
        _pick(idx > 0, lambda: time.sleep(_POLL_INTERVAL_SECONDS), lambda: None)
        meta = _http_json(f"{url}/runs/{run_id}", token, "GET", None)
        return _pick(
            _is_fault(meta),
            lambda: meta,
            lambda: _log_poll_status(run_id, meta),
        )

    try:
        return next(
            filter(
                lambda res: _is_fault(res) or res.get("status") in _TERMINAL_STATUSES,
                map(_step, range(_MAX_POLL_STEPS)),
            ),
            _fault(
                "run_remote_http",
                "poll_timeout",
                "terminal status before poll timeout",
                run_id,
                f"Inspect remote run {run_id} manually.",
            ),
        )
    except KeyboardInterrupt:
        return _cancel_remote_run(url, token, run_id)


def _emit_failure_diagnostics(meta):
    summary = meta.get("summary")
    error = meta.get("error")
    log_tail = meta.get("log_tail")
    _pick(bool(error), lambda: sys.stderr.write(f"mutate-affected: remote error: {error}\n"), lambda: None)
    _pick(
        isinstance(summary, dict),
        lambda: sys.stderr.write(f"mutate-affected: remote summary: {json.dumps(summary, sort_keys=True)}\n"),
        lambda: None,
    )
    _pick(
        isinstance(log_tail, str) and bool(log_tail.strip()),
        lambda: sys.stderr.write(f"--- remote log tail ---\n{log_tail}\n"),
        lambda: None,
    )
    sys.stderr.flush()


def _finalize_remote_run(meta, tree_sha, targets, run_id):
    verified = verify_receipt_match(meta, tree_sha, targets, run_id)
    return _pick(
        _is_fault(verified),
        lambda: _report_and_return_fault(meta, verified),
        lambda: _cache_and_print_outcome(tree_sha, verified, targets),
    )


def _report_and_return_fault(meta, fault):
    _emit_failure_diagnostics(meta)
    return fault


def _cache_and_print_outcome(tree_sha, outcome, targets):
    _write_cached_receipt(tree_sha, outcome["runId"], targets)
    sys.stdout.write(outcome["message"] + "\n")
    sys.stdout.flush()
    return outcome


def _submit_and_wait_remote(context):
    payload_or_fault = context["payload"]
    return _pick(
        _is_fault(payload_or_fault),
        lambda: payload_or_fault,
        lambda: _post_and_poll_remote(context, payload_or_fault),
    )


def _post_and_poll_remote(context, payload):
    url = context["url"]
    token = context["token"]
    created = _http_json(f"{url}/runs", token, "POST", payload)
    return _pick(
        _is_fault(created),
        lambda: created,
        lambda: _after_post_created(context, created),
    )


def _after_post_created(context, created):
    run_id = str(created.get("run_id") or "").strip()
    return _pick(
        not run_id,
        lambda: _fault(
            "run_remote_http",
            "missing_run_id",
            "run_id in POST /runs response",
            created,
            "Verify remote runner API compatibility.",
        ),
        lambda: _poll_and_finalize(context, run_id),
    )


def _poll_and_finalize(context, run_id):
    sys.stderr.write(
        f"mutate-affected: submitted remote run {run_id} "
        f"(tree {context['treeSha'][:12]}, targets={context['targets']})\n"
    )
    sys.stderr.flush()
    final_meta = _poll_remote_run(context["url"], context["token"], run_id)
    return _pick(
        _is_fault(final_meta),
        lambda: final_meta,
        lambda: _finalize_remote_run(final_meta, context["treeSha"], context["targets"], run_id),
    )


def _try_cached_fast_path(context):
    cached_id = context["cachedRunId"]
    meta = _http_json(f"{context['url']}/runs/{cached_id}", context["token"], "GET", None)
    verified = _pick(
        _is_fault(meta),
        lambda: meta,
        lambda: verify_receipt_match(meta, context["treeSha"], context["targets"], cached_id),
    )
    return _pick(
        _is_fault(verified),
        lambda: _log_cache_miss_and_submit(cached_id, verified, context),
        lambda: _print_verified_outcome(verified),
    )


def _log_cache_miss_and_submit(cached_id, reason, context):
    sys.stderr.write(
        f"mutate-affected: cached receipt {cached_id} not reusable ({reason['code']}); submitting fresh remote run.\n"
    )
    sys.stderr.flush()
    return _submit_and_wait_remote(context)


def _print_verified_outcome(outcome):
    sys.stdout.write(outcome["message"] + "\n")
    sys.stdout.flush()
    return outcome


# hd: run_local
def run_local(context):
    """Execute local workspace mutation adequacy via uv run --all-packages python mutate.py."""
    targets = list(context["targets"])
    proc = subprocess.run(
        ["uv", "run", "--all-packages", "python", "mutate.py", *targets],
        cwd=str(_PYTHON_DIR),
        check=False,
    )
    return _pick(
        proc.returncode == 0,
        lambda: {
            "exitCode": 0,
            "message": "mutate-affected: local mutation gate passed.",
            "runId": "",
            "treeSha": "",
        },
        lambda: _fault(
            "run_local",
            "local_mutation_failed",
            "exit code 0 from local mutate.py",
            proc.returncode,
            "Fix surviving or undecided mutants reported above.",
        ),
    )


# hd: run_remote_http
def run_remote_http(context):
    """Use verified cached receipt fast-path or submit, poll, cancel on Ctrl+C, verify, and cache."""
    has_cached = bool(context.get("cachedRunId"))
    return _pick(
        has_cached,
        lambda: _try_cached_fast_path(context),
        lambda: _submit_and_wait_remote(context),
    )


# hd: verify_remote_receipt
def verify_remote_receipt(context):
    """Verify an explicitly provided HONEST_MUTATION_RECEIPT_ID fail-closed over HTTP."""
    run_id = context["receiptId"]
    meta = _http_json(f"{context['url']}/runs/{run_id}", context["token"], "GET", None)
    return _pick(
        _is_fault(meta),
        lambda: meta,
        lambda: _verify_explicit_receipt(meta, context, run_id),
    )


def _verify_explicit_receipt(meta, context, run_id):
    verified = verify_receipt_match(meta, context["treeSha"], context["targets"], run_id)
    return _pick(
        _is_fault(verified),
        lambda: verified,
        lambda: _cache_and_print_outcome(context["treeSha"], verified, context["targets"]),
    )


MUTATION_BACKENDS = {
    "local": run_local,
    "remote_http": run_remote_http,
    "remote_receipt": verify_remote_receipt,
}


def _dispatch_backend(backend_key, context):
    return _pick(
        backend_key in MUTATION_BACKENDS,
        lambda: MUTATION_BACKENDS[backend_key](context),
        lambda: _no_match_backend("orchestrate_mutation", backend_key),
    )


def _prepare_and_dispatch_remote(resolved, targets):
    git_state = read_git_state()
    return _pick(
        _is_fault(git_state),
        lambda: git_state,
        lambda: _dispatch_with_git_state(resolved, targets, git_state),
    )


def _dispatch_with_git_state(resolved, targets, git_state):
    cached = _pick(
        resolved["backend"] == "remote_http",
        lambda: read_cached_receipt_id(git_state["treeSha"]),
        lambda: {"runId": ""},
    )
    payload = _pick(
        resolved["backend"] == "remote_http",
        lambda: build_run_payload(
            git_state["baseCommit"],
            targets,
            resolved["workers"],
            git_state["patch"],
            git_state["baseError"],
        ),
        lambda: None,
    )
    context = {
        "backend": resolved["backend"],
        "url": resolved["url"],
        "token": resolved["token"],
        "workers": resolved["workers"],
        "receiptId": resolved["receiptId"],
        "targets": list(targets),
        "treeSha": git_state["treeSha"],
        "baseCommit": git_state["baseCommit"],
        "patch": git_state["patch"],
        "baseError": git_state["baseError"],
        "cachedRunId": cached["runId"],
        "payload": payload,
    }
    return _dispatch_backend(resolved["backend"], context)


# hd: orchestrate_mutation
def orchestrate_mutation(targets):
    """Read env/git state, resolve closed backend, and dispatch via MUTATION_BACKENDS."""
    env_config = read_env_config()
    resolved = resolve_backend(env_config)
    return _pick(
        _is_fault(resolved),
        lambda: resolved,
        lambda: _pick(
            resolved["backend"] == "local",
            lambda: _dispatch_backend(
                "local",
                {
                    "backend": "local",
                    "url": "",
                    "token": "",
                    "workers": resolved["workers"],
                    "receiptId": "",
                    "targets": list(targets),
                    "treeSha": "",
                    "baseCommit": "",
                    "patch": "",
                    "baseError": "",
                    "cachedRunId": "",
                    "payload": None,
                },
            ),
            lambda: _prepare_and_dispatch_remote(resolved, targets),
        ),
    )


# hd: run_cli
def run_cli(targets):
    """Thin input door forwarding sorted staged mutation target selectors to orchestrate_mutation."""
    return orchestrate_mutation(targets)


def _cli_main():
    result = run_cli(sys.argv[1:])
    exit_code = _pick(
        _is_fault(result),
        lambda: _print_fault_and_code(result),
        lambda: int(result.get("exitCode", 0)),
    )
    raise SystemExit(exit_code)


def _print_fault_and_code(fault):
    sys.stderr.write(f"mutate-affected: FAIL ({fault['code']}) — {fault['whatWentWrong']}\n")
    sys.stderr.write(f"mutate-affected: hint — {fault['whatToDoInstead']}\n")
    sys.stderr.flush()
    return 1


_MAIN_ENTRY = {True: _cli_main, False: lambda: None}
_MAIN_ENTRY[__name__ == "__main__"]()
