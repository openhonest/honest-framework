"""Carry a nested cleanup refusal to the mutation worker without changing probe verdicts."""

import sys

import honest_test


def reject_cleanup_fault(result):
    if isinstance(result, dict) and result.get("code") == "mutation_cleanup_failed":
        print(result["message"], file=sys.stderr)
        raise SystemExit(86)
    return result


def run_mutant_suite(*args, **kwargs):
    return reject_cleanup_fault(honest_test.run_mutant_suite(*args, **kwargs))


def run_suite(*args, **kwargs):
    return reject_cleanup_fault(honest_test.run_suite(*args, **kwargs))
