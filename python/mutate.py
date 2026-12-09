"""The mutation gate command (honest-test section 9.6). It holds the run's root and bounds and makes no check of its own.

uv run python mutate.py [module | module:part-of-a-file-name]... [--evidence-report=<path>]
Every invocation is handed to honest_mutation.run.run_report, which python/honest-mutation/honest-mutation.hd declares.
"""

import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# The harness that runs is a copy of the one in this workspace, whatever the caller's directory or search path holds. A selector can
# name a file of the harness itself, and the copy keeps the code that controls the run apart from the file that run varies. A worker
# imports this file again on start and takes the import path of the process that started it, so only a process that was not started by another copies.
sys.dont_write_bytecode = True
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
if __name__ != "__mp_main__":
    _CONTROLLER = Path(tempfile.mkdtemp(prefix="honest-mutation-controller-")).resolve()
    shutil.copytree(ROOT / "honest-mutation" / "src", _CONTROLLER / "src", ignore=shutil.ignore_patterns("__pycache__"))
    atexit.register(shutil.rmtree, _CONTROLLER, True)
    sys.path.insert(0, str(_CONTROLLER / "src"))

from honest_mutation.run import claim_directory, read_owner, run_report, sweep_stale  # noqa: E402

# These bound a change that does not terminate, and nothing else, so they sit far above the cost of one honest run.
_TIMEOUT_SECONDS = 30
_DEADLINE_SECONDS = 45
# The parent kills a worker that passes the cap. The worker count keeps all of them under the ceiling.
_MEMORY_CEILING_BYTES = 6 * 1024**3
_PARENT_RESERVE_BYTES = 1536 * 1024**2
_WORKER_RSS_CAP_BYTES = 512 * 1024**2
_WORKERS = max(1, min((os.cpu_count() or 2) - 1, (_MEMORY_CEILING_BYTES - _PARENT_RESERVE_BYTES) // _WORKER_RSS_CAP_BYTES))


def main(argv):
    claim_directory(str(_CONTROLLER), "owner.json", read_owner())
    sweep_stale(tempfile.gettempdir())
    bounds = {"timeout_seconds": _TIMEOUT_SECONDS, "deadline_seconds": _DEADLINE_SECONDS, "memory_bytes": _WORKER_RSS_CAP_BYTES}
    return run_report(argv, str(ROOT), bounds, _WORKERS)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
