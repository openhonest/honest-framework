"""`python -m honest_test [src_dir]` — the CLI door (section 11).

The host starts a run here; the module's own run_cli hands src_dir to run_suite and
returns the RunReport or a Fault. This file adds no function to the module's declared
surface — it only routes the command-line argument to the declared door.
"""

import json
import sys
from pathlib import Path

from honest_test import run_cli
from honest_type import is_fault

# inherits: hd=python/honest-test/honest-test.hd::run_cli -> feature=specs/features/honest-test.feature::run_cli reports its returned Fault as an unsuccessful process exit -> test=python/honest-test/conformance/probe_cli_host.py::probe_fault_exits_unsuccessfully
# inherits: hd=python/honest-test/honest-test.hd::run_cli -> feature=specs/features/honest-test.feature::run_cli exits successfully after a completed run -> test=python/honest-test/conformance/probe_cli_host.py::probe_completed_run_exits_successfully
if __name__ == "__main__":
    src_dir = (sys.argv[1:] or ["."])[0]
    match Path(src_dir).is_dir():
        case False:
            sys.stderr.write(f"{src_dir}: cannot read a source directory here. Pass an existing source directory.\n")
            raise SystemExit(2)
    result = run_cli(src_dir)
    match is_fault(result):
        case True:
            sys.stderr.write(f"{result['code']}: {result['message']}\n")
            match result["code"]:
                case "mutation_baseline_failed":
                    sys.stderr.write(json.dumps(result["detail"]) + "\n")
            raise SystemExit(1)
    match "mutation_undecided" in result:
        case True:
            raise SystemExit(1)

    match result:
        case {"problem": problem, "remedy": remedy}:
            # probe_fault_exits_unsuccessfully: status 2, Fault problem and remedy on stderr.
            sys.stderr.write(f"{problem}\n{remedy}\n")
            sys.exit(2)
        # probe_completed_run_exits_successfully: a RunReport matches no case, so the
        # process falls through to the implicit status 0 with an empty stderr.
