"""The console-script and module entry for honest-check (§2.1)."""

import sys

from .orchestrate import _run_command


# inherits: hd=python/honest-check/honest-check-command.hd::entry_point -> feature=specs/features/honest-check.feature::entry_point reports declaration admission failure through the shell in either mode -> test=python/honest-check/conformance/probe_cli_declaration_exit.py::probe_cli_declaration_exit
# inherits: hd=python/honest-check/honest-check-command.hd::entry_point -> feature=specs/features/honest-check.feature::entry_point returns exact integer status for completed shell calls -> test=python/honest-check/conformance/probe_cli_completed_exit.py::probe_cli_completed_exit
# hd: entry_point
def entry_point() -> int:
    plan = _run_command(sys.argv[1:], "shell")
    for exception in plan["exceptions"]:
        raise exception
    return plan["value"]


if __name__ == "__main__":
    sys.exit(entry_point())
