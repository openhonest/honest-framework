from collections.abc import Mapping, Sequence
from functools import reduce
from honest_type import is_fault

reach_kinds = frozenset(('root', 'subtree', 'owned', 'assigned', 'workspace'))
access_modes = frozenset(('read', 'mutate_owned', 'manage_root'))
user_statuses = frozenset(('active', 'inactive', 'archived'))
page_denied_actions = frozenset(('redirect_home', 'deny_403', '403'))

_is_mapping = lambda value: isinstance(value, Mapping)
_is_str = lambda value: isinstance(value, str)
_is_nonempty_str = lambda value: isinstance(value, str) and len(value.strip()) > 0
_is_int = lambda value: isinstance(value, int) and not isinstance(value, bool)
_is_list_like = lambda value: isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray))

def _no_match_fault(fn_name: str, field: str, expected: list[str], received: any) -> dict:
    return {
        "is_err": True,
        "code": "no_match",
        "message": f"{fn_name}: expected {field} in {expected!r}, received {received!r}",
        "detail": {"function": fn_name, "field": field, "expected": expected, "received": received},
    }

def _access_fault(fn_name: str, code: str, message: str, detail: dict) -> dict:
    return {
        "is_err": True,
        "code": code,
        "message": f"{fn_name}: {message}",
        "detail": {"function": fn_name, **detail},
    }

def check_user_status(status: any) -> dict:
    clean = str(status or "").strip().lower()
    checks = (
        (not _is_str(status), lambda: _no_match_fault("check_user_status", "status", list(user_statuses), status)),
        (clean == "active", lambda: {"ok": True, "status": "active"}),
        (clean == "inactive", lambda: _access_fault("check_user_status", "account_inactive", "account is inactive", {})),
        (clean == "archived", lambda: _access_fault("check_user_status", "account_archived", "account is archived", {})),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: _no_match_fault("check_user_status", "status", list(user_statuses), status),
    }[failed is not None]()

def resolve_start_route(principal: any, fallback_route: any) -> str:
    p = {True: lambda: dict(principal or {}), False: lambda: {}}[_is_mapping(principal)]()
    fb = {True: lambda: str(fallback_route or "").strip(), False: lambda: ""}[_is_str(fallback_route)]()
    start = str(p.get('startRoute') or "")
    landing = str(p.get('landingRoute') or "")
    home = str(p.get('home_route') or "")
    alt = str(p.get('landing') or "")
    checks = (
        (_is_nonempty_str(start), lambda: start),
        (_is_nonempty_str(landing), lambda: landing),
        (_is_nonempty_str(home), lambda: home),
        (_is_nonempty_str(alt), lambda: alt),
        (True, lambda: fb),
    )
    picked = next(filter(lambda pair: pair[0], checks))[1]()
    return {True: lambda: f"/{picked}", False: lambda: picked}[not picked.startswith("/")]()

def _expand_org_step(acc: list[str], org_nodes: list[dict[str, any]]) -> list[str]:
    items = {True: lambda: list(org_nodes), False: lambda: []}[_is_list_like(org_nodes)]()
    return sorted(set(acc + list(map(lambda n: str(n.get("id") or "").strip().lower(), filter(lambda n: str(n.get("parent_id") or n.get("parentId") or n.get("parent") or "").strip().lower() in acc, items)))))

def expand_org_descendants(root_nodes: any, org_nodes: any) -> list[str]:
    roots = {True: lambda: list(root_nodes), False: lambda: []}[_is_list_like(root_nodes)]()
    nodes = {True: lambda: list(filter(_is_mapping, org_nodes)), False: lambda: []}[_is_list_like(org_nodes)]()
    seed = sorted(set(map(lambda s: s.strip().lower(), filter(_is_str, roots))))
    return sorted(set(reduce(lambda acc, _: _expand_org_step(acc, nodes), range(len(nodes) + 1), seed)))

def _grant_role_keys(grant: any) -> list[str]:
    checked = dict(grant or {})
    roles = list(checked.get('roles') or [])
    role = str(checked.get('role') or "")
    return sorted(
        set(
            list(map(lambda s: str(s or "").strip().lower(), filter(lambda r: _is_str(r), roles))) +
            list(filter(lambda s: s, [(lambda s: str(s or "").strip().lower())(role)]))
        )
    )

def _role_permissions(role_key: any, roles: any) -> list[str]:
    key = {True: lambda: role_key.strip().lower(), False: lambda: ""}[_is_str(role_key)]()
    items = {True: lambda: list(filter(_is_mapping, roles)), False: lambda: []}[_is_list_like(roles)]()
    found = next(filter(lambda r: r.get("id") and str(r["id"]).strip().lower() == key or r.get("name") and str(r["name"]).strip().lower() == key, items), None)
    permissions = {True: lambda: list(found.get("permissions") or []), False: lambda: []}[found is not None]()
    return sorted(set(list(map(lambda s: str(s or "").strip().lower(), filter(lambda s: _is_str(s), permissions)))))

def _grant_permissions(grant: any, roles: any) -> list[str]:
    role_keys = _grant_role_keys(grant)
    return sorted(set(reduce(lambda acc, key: acc + list(_role_permissions(key, roles)), role_keys, [])))

def resolve_principal_permissions(user_id: any, grants: any, roles: any) -> list[str]:
    u = str(user_id or "")
    items = {True: lambda: list(filter(_is_mapping, list(grants or []))), False: lambda: []}[_is_list_like(grants)]()
    recs = list(filter(lambda g: str(g.get('user') or "") == u, items))
    return sorted(set(reduce(lambda acc, grant: acc + list(_grant_permissions(grant, roles)), recs, [])))

def _subtree_resources(nodes: any, resources: any, org_nodes: any) -> list[str]:
    # Bind safe views
    ns = {True: lambda: list(nodes), False: lambda: []}[_is_list_like(nodes)]()
    rs = {True: lambda: list(filter(_is_mapping, resources)), False: lambda: []}[_is_list_like(resources)]()
    ons = {True: lambda: list(org_nodes), False: lambda: []}[_is_list_like(org_nodes)]()

    # Expand org descendants
    expanded_descendants = expand_org_descendants(ns, ons)

    # Filter resources whose orgNode is in expanded descendants
    filtered_resources = list(filter(lambda r: str(r.get('orgNode') or "").strip().lower() in expanded_descendants, rs))

    # Extract resource IDs and sort them
    resource_ids = sorted(set(map(lambda r: str(r.get('id') or "").strip().lower(), filtered_resources)))

    return resource_ids

def resolve_grant_resources(user_id: any, grant: any, resources: any, org_nodes: any) -> list[str] | dict:
    """Resolve resource IDs reachable by a single grant across closed reach_kinds."""
    g = {True: lambda: dict(grant or {}), False: lambda: {}}[_is_mapping(grant)]()
    rs = {True: lambda: list(filter(_is_mapping, resources)), False: lambda: []}[_is_list_like(resources)]()
    ons = {True: lambda: list(org_nodes), False: lambda: []}[_is_list_like(org_nodes)]()
    reach = dict(g.get('reach') or {})
    rtype = str(reach.get('type') or "").strip().lower()
    HANDLERS = {
        'root': lambda: sorted(set(map(lambda r: str(r.get('id') or "").strip().lower(), rs))),
        'subtree': lambda: _subtree_resources(list(map(lambda s: str(s or "").strip().lower(), list(reach.get('nodes') or []))), rs, ons),
        'owned': lambda: sorted(set(map(lambda r: str(r.get('id') or "").strip().lower(), filter(lambda r: str(user_id or "") in list(r.get('owners') or []), rs)))),
        'assigned': lambda: sorted(set(map(lambda r: str(r.get('id') or "").strip().lower(), filter(lambda r: str(user_id or "") in list(r.get('assigned') or []), rs)))),
        'workspace': lambda: sorted(set(map(lambda r: str(r.get('id') or "").strip().lower(), filter(lambda r: str(r.get('workspace') or "") in list(map(lambda s: str(s or "").strip().lower(), list(reach.get('workspaces') or []))), rs)))),
    }
    return {True: lambda: HANDLERS[rtype](), False: lambda: _no_match_fault("resolve_grant_resources", "reach.type", sorted(reach_kinds), rtype)}[rtype in HANDLERS]()

def _matching_user_grants(uid: str, grants: any, roles: any, req: str) -> list[dict]:
    safe_g = {True: lambda: list(filter(_is_mapping, grants)), False: lambda: []}[_is_list_like(grants)]()
    return list(filter(lambda g: _is_str(g.get("user")) and g["user"].strip().lower() == uid and (not req or req in _grant_permissions(g, roles)), safe_g))

def resolve_reachable_resources(user_id: any, grants: any, roles: any, resources: any, org_nodes: any, required_permission: any) -> dict:
    uid = {True: lambda: str(user_id or "").strip().lower(), False: lambda: ""}[_is_str(user_id)]()
    req = {True: lambda: str(required_permission or "").strip(), False: lambda: ""}[_is_str(required_permission)]()
    matching = _matching_user_grants(uid, grants, roles, req)
    results = list(map(lambda g: resolve_grant_resources(uid, g, resources, org_nodes), matching))
    failed = next(filter(is_fault, results), None)
    return {True: lambda: failed, False: lambda: {"ok": True, "user_id": uid, "resource_ids": sorted(set(reduce(lambda a, b: a + list(b), results, [])))}}[failed is not None]()

def _resolve_denied_action(req: str, when_denied: any) -> dict:
    wd = {True: lambda: when_denied.strip().lower(), False: lambda: "redirect_home"}[_is_str(when_denied) and bool(when_denied.strip())]()
    HANDLERS = {"redirect_home": lambda: {"ok": True, "allowed": False, "action": "redirect_home", "required_permission": req}, "deny_403": lambda: {"ok": True, "allowed": False, "action": "deny_403", "required_permission": req}, "403": lambda: {"ok": True, "allowed": False, "action": "deny_403", "required_permission": req}}
    return {True: lambda: HANDLERS[wd](), False: lambda: _no_match_fault("guard_route", "whenDenied", sorted(page_denied_actions), wd)}[wd in HANDLERS]()

def guard_route(principal: any, user_permissions: any, required_permission: any, when_denied: any) -> dict:
    p = {True: lambda: principal, False: lambda: {}}[_is_mapping(principal)]()
    st_raw = p.get("status")
    st = check_user_status({True: lambda: "active", False: lambda: st_raw}[st_raw is None]())
    perms = {True: lambda: list(filter(_is_str, user_permissions)), False: lambda: []}[_is_list_like(user_permissions)]()
    perm_set = frozenset(map(lambda s: s.strip(), perms))
    req = {True: lambda: required_permission.strip(), False: lambda: ""}[_is_str(required_permission)]()
    wd = {True: lambda: when_denied.strip().lower(), False: lambda: "redirect_home"}[_is_str(when_denied) and bool(when_denied.strip())]()
    checks = (
        ((_is_mapping(principal) and is_fault(principal), lambda: principal), (not _is_mapping(principal), lambda: _access_fault("guard_route", "principal_invalid", "expected mapping principal", {})), (is_fault(st), lambda: st), (not req or req in perm_set, lambda: {"ok": True, "allowed": True, "action": "allow", "required_permission": req}))
    )
    failed = next(filter(lambda pair: pair[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: _resolve_denied_action(req, wd),
    }[failed is not None]()

def _check_mutation_reach(mode: str, rtype: str) -> dict:
    HANDLERS = {
        "read": lambda: {True: lambda: {"ok": True, "allowed": True, "access_mode": mode, "reach_type": rtype}, False: lambda: _no_match_fault("guard_mutation", "reach.type", sorted(reach_kinds), rtype)}[rtype in reach_kinds](),
        "mutate_owned": lambda: {True: lambda: {"ok": True, "allowed": True, "access_mode": mode, "reach_type": rtype}, False: lambda: _access_fault("guard_mutation", "reach_insufficient", f"mutate_owned requires root/subtree/owned, received {rtype!r}", {"access_mode": "mutate_owned", "reach_type": rtype})}[rtype in ("root", "subtree", "owned")](),
        "manage_root": lambda: {True: lambda: {"ok": True, "allowed": True, "access_mode": mode, "reach_type": rtype}, False: lambda: _access_fault("guard_mutation", "reach_insufficient", f"manage_root requires root, received {rtype!r}", {"access_mode": "manage_root", "reach_type": rtype})}[rtype == "root"](),
    }
    return {True: lambda: HANDLERS[mode](), False: lambda: _no_match_fault("guard_mutation", "access_mode", sorted(access_modes), mode)}[mode in HANDLERS]()

def guard_mutation(principal: any, grant: any, user_permissions: any, required_permission: any, access_mode: any) -> dict:
    p = {True: lambda: principal, False: lambda: {}}[_is_mapping(principal)]()
    g = {True: lambda: grant, False: lambda: {}}[_is_mapping(grant)]()
    st_raw = p.get("status")
    st = check_user_status({True: lambda: "active", False: lambda: st_raw}[st_raw is None]())
    perms = {True: lambda: list(filter(_is_str, user_permissions)), False: lambda: []}[_is_list_like(user_permissions)]()
    perm_set = frozenset(map(lambda s: s.strip(), perms))
    req = {True: lambda: required_permission.strip(), False: lambda: ""}[_is_str(required_permission)]()
    mode = {True: lambda: access_mode.strip().lower(), False: lambda: ""}[_is_str(access_mode)]()
    reach_obj = g.get("reach")
    reach = {True: lambda: reach_obj, False: lambda: {}}[_is_mapping(reach_obj)]()
    rtype = {True: lambda: reach["type"].strip().lower(), False: lambda: ""}[_is_str(reach.get("type"))]()

    checks = (
        ((_is_mapping(principal) and is_fault(principal), lambda: principal), (not _is_mapping(principal), lambda: _access_fault("guard_mutation", "principal_invalid", "expected mapping principal", {})), (is_fault(st), lambda: st), (bool(req) and req not in perm_set, lambda: _access_fault("guard_mutation", "permission_denied", f"missing required permission {req!r}", {"required_permission": req})), (not _is_mapping(grant), lambda: _access_fault("guard_mutation", "grant_invalid", "expected mapping grant", {})), (_is_mapping(grant) and is_fault(grant), lambda: grant))
    )
    failed = next(filter(lambda pair: pair[0], checks), None)

    return {True: lambda: failed[1](), False: lambda: _check_mutation_reach(mode, rtype)}[failed is not None]()

def verify_live_grants(session_grants_version: any, live_principal: any) -> dict:
    p = {True: lambda: dict(live_principal or {}), False: lambda: {}}[_is_mapping(live_principal)]()
    st_raw = p.get("status")
    st = check_user_status({True: lambda: "active", False: lambda: st_raw}[st_raw is None]())
    live_ver = p.get("grants_version")
    checks = (
        ((_is_mapping(live_principal) and is_fault(live_principal), lambda: live_principal), (not _is_mapping(live_principal), lambda: _access_fault("verify_live_grants", "principal_invalid", "expected mapping live_principal", {})), (not _is_int(session_grants_version), lambda: _access_fault("verify_live_grants", "grants_version_invalid", "expected int session_grants_version", {})), (is_fault(st), lambda: st), (not _is_int(live_ver), lambda: _access_fault("verify_live_grants", "grants_version_invalid", "expected int live grants_version", {})), ((_is_int(live_ver) and _is_int(session_grants_version) and live_ver != session_grants_version), lambda: _access_fault("verify_live_grants", "grants_version_stale", f"expected grants_version {live_ver}, received {session_grants_version}", {"expected": live_ver, "received": session_grants_version})))
    )
    failed = next(filter(lambda pair: pair[0], checks), None)
    return {True: lambda: failed[1](), False: lambda: {"ok": True, "valid": True, "grants_version": live_ver}}[failed is not None]()

def filter_records_by_resources(records: any, reachable_resource_ids: any, selected_resource_id: any, resource_key: any) -> list[dict]:
    recs = {True: lambda: list(filter(_is_mapping, records)), False: lambda: []}[_is_list_like(records)]()
    raw_ids = {True: lambda: list(reachable_resource_ids), False: lambda: []}[_is_list_like(reachable_resource_ids)]()
    allowed = frozenset(map(lambda b: b.strip().lower(), filter(_is_nonempty_str, raw_ids)))
    sel = {True: lambda: selected_resource_id.strip().lower(), False: lambda: ""}[_is_str(selected_resource_id)]()
    rkey = {True: lambda: resource_key.strip(), False: lambda: "resourceId"}[_is_nonempty_str(resource_key)]()
    has_key = any(map(lambda r: _is_nonempty_str(r.get(rkey)), recs))
    effective = {True: lambda: frozenset((sel,)), False: lambda: allowed}[bool(sel) and (sel in allowed)]()
    return {True: lambda: recs, False: lambda: list(filter(lambda r: _is_nonempty_str(r.get(rkey)) and r[rkey].strip().lower() in effective, recs))}[not has_key]()
