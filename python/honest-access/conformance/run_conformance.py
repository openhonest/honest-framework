"""Deterministic conformance runner for honest-access (generated from tests/test_honest_access.py)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / 'src', ROOT / 'tests'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from test_honest_access import (
    test__no_match_fault,
    test__access_fault,
    test_check_user_status,
    test_resolve_start_route,
    test__expand_org_step,
    test_expand_org_descendants,
    test__grant_role_keys,
    test__role_permissions,
    test__grant_permissions,
    test_resolve_principal_permissions,
    test__subtree_resources,
    test_resolve_grant_resources,
    test__matching_user_grants,
    test_resolve_reachable_resources,
    test__resolve_denied_action,
    test_guard_route,
    test__check_mutation_reach,
    test_guard_mutation,
    test_verify_live_grants,
    test_filter_records_by_resources,
)


def run() -> int:
    test__no_match_fault()
    test__access_fault()
    test_check_user_status()
    test_resolve_start_route()
    test__expand_org_step()
    test_expand_org_descendants()
    test__grant_role_keys()
    test__role_permissions()
    test__grant_permissions()
    test_resolve_principal_permissions()
    test__subtree_resources()
    test_resolve_grant_resources()
    test__matching_user_grants()
    test_resolve_reachable_resources()
    test__resolve_denied_action()
    test_guard_route()
    test__check_mutation_reach()
    test_guard_mutation()
    test_verify_live_grants()
    test_filter_records_by_resources()
    print("honest-access conformance: 20 tests passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
