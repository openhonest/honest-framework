"""Carry a nested cleanup refusal to the mutation worker without changing probe verdicts."""

import sys
from unittest.mock import patch

import honest_test
from honest_test import io_boundary


def reject_cleanup_fault(result):
    if isinstance(result, dict) and result.get("code") == "mutation_cleanup_failed":
        print(result["message"], file=sys.stderr)
        raise SystemExit(86)
    return result


def run_mutant_suite(*args, **kwargs):
    return reject_cleanup_fault(honest_test.run_mutant_suite(*args, **kwargs))


def run_suite(*args, **kwargs):
    return reject_cleanup_fault(honest_test.run_suite(*args, **kwargs))


def observe_existing_child(child, *, deadline_seconds, **bounds):
    with patch.object(io_boundary, "_start_mutation_child", return_value=child):
        return reject_cleanup_fault(
            io_boundary._launch_bounded_child("already started", bounds, deadline_seconds=deadline_seconds)
        )
