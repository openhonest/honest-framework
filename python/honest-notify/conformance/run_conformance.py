"""honest-notify conformance runner — drives all pure 14B contract/mutation tests + live honest-alerts integration."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run_module_tests(mod) -> tuple[int, list[str]]:
    passed = 0
    failures: list[str] = []
    for attr in sorted(dir(mod)):
        if not attr.startswith("test_"):
            continue
        fn = getattr(mod, attr)
        if not callable(fn):
            continue
        try:
            fn()
            passed += 1
        except BaseException as exc:
            failures.append(f"{mod.__name__}::{attr}: {type(exc).__name__}: {exc}")
    return passed, failures


def main() -> int:
    import honest_notify

    expected_all = {
        "evaluate_notify_workflow",
        "normalize_provider_feedback",
        "plan_user_notification",
        "project_preferences",
        "resolve_delivery_timing",
    }
    assert set(honest_notify.__all__) == expected_all, f"Unexpected __all__: {honest_notify.__all__!r}"
    total_passed = 1
    all_failures: list[str] = []
    files = ["test_honest_notify.py", "test_alerts_integration.py"]
    for fname in files:
        fpath = _HERE / fname
        if not fpath.is_file():
            continue
        mod = _load_module(fname[:-3], fpath)
        p, errs = _run_module_tests(mod)
        total_passed += p
        all_failures.extend(errs)
    total = total_passed + len(all_failures)
    print(f"honest-notify conformance: {total_passed} passed, {len(all_failures)} failed, {total} total")
    for err in all_failures:
        print(f"  FAIL  {err}", file=sys.stderr)
    return 1 if all_failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
