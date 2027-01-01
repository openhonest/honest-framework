"""honest-access: domain-agnostic RBAC, hierarchical Reach, guards, and resource scoping."""

from honest_access.domain import (
    check_user_status,
    resolve_start_route,
    expand_org_descendants,
    resolve_principal_permissions,
    resolve_grant_resources,
    resolve_reachable_resources,
    guard_route,
    guard_mutation,
    verify_live_grants,
    filter_records_by_resources,
)

__all__ = [
    "check_user_status",
    "resolve_start_route",
    "expand_org_descendants",
    "resolve_principal_permissions",
    "resolve_grant_resources",
    "resolve_reachable_resources",
    "guard_route",
    "guard_mutation",
    "verify_live_grants",
    "filter_records_by_resources",
]
