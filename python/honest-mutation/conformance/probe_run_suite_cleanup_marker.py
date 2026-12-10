# scenario: run_suite distinguishes the Honest Test cleanup marker from ordinary suite errors
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_suite -> feature=specs/features/honest-mutation.feature::run_suite distinguishes the Honest Test cleanup marker from ordinary suite errors
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


_DRIVER = """
import sys
from honest_mutation.capture import suite_outcome
from honest_mutation.worker import prepare_worker, run_suite

root, module, expected, fixtured = sys.argv[1:]
suite = prepare_worker(root, module, None, {})
run = run_suite(suite, {"fqmn": "inert_control", "source": "", "path": root + "/inert.py"}, 30, fixtured == "yes")
print(suite_outcome(run["ending"], run["errno"])["observation"] == expected)
"""


def probe_run_suite_cleanup_marker():
    cases = (
        ("test", "raise SystemExit(86)", "undecided", "no"),
        ("other", "raise SystemExit(86)", "caught", "no"),
        ("test", "raise PermissionError(1, 'ordinary suite failure')", "caught", "no"),
        ("test", "raise SystemExit(2)", "caught", "no"),
        ("other", "raise SystemExit(2)", "undecided", "yes"),
    )
    for module, source, expected, fixtured in cases:
        with TemporaryDirectory() as directory:
            conformance = Path(directory) / f"honest-{module}" / "conformance"
            conformance.mkdir(parents=True)
            (conformance / "run_conformance.py").write_text(source)
            result = subprocess.run(
                [sys.executable, "-c", _DRIVER, directory, module, expected, fixtured],
                capture_output=True, text=True, timeout=35, check=False,
            )
            if result.returncode != 0 or result.stdout.strip() != "True":
                return [f"{module} {source}: {result.stdout!r} {result.stderr!r}"]
    return []
