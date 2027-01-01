from functools import reduce
from honest_type import is_fault

reach_kinds = frozenset(('root', 'subtree', 'owned', 'assigned', 'workspace'))
access_modes = frozenset(('read', 'mutate_owned', 'manage_root'))
user_statuses = frozenset(('active', 'inactive', 'archived'))
page_denied_actions = frozenset(('redirect_home', 'deny_403', '403'))

def _no_match_fault(fn_name: str, field: str, expected: list[str], received: str) -> dict:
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

def check_user_status(status: str) -> dict:
    st = str(status or "").strip().lower()
    handlers = {
        "active": lambda: {"ok": True, "status": "active"},
        "inactive": lambda: _access_fault("check_user_status", "account_inactive", "principal account is inactive", {"status": "inactive"}),
        "archived": lambda: _access_fault("check_user_status", "account_archived", "principal account is archived", {"status": "archived"}),
    }
    return {True: lambda: handlers[st](), False: lambda: _no_match_fault("check_user_status", "status", ["active", "archived", "inactive"], st)}[st in handlers]()

def resolve_start_route(principal: dict, fallback_route: str) -> str:
    candidates = [
        str(principal.get("startRoute") or "").strip(),
        str(principal.get("landingRoute") or "").strip(),
        str(principal.get("home_route") or "").strip(),
        str(principal.get("landing") or "").strip(),
        str(fallback_route or "").strip(),
        "/",
    ]
    picked = next(filter(lambda s: bool(s), candidates))
    return {True: lambda: picked, False: lambda: f"/{picked}"}[picked.startswith("/")]()

def _expand_org_step(acc: list[str], org_nodes: list[dict]) -> list[str]:
    seen = set(acc)
    step = list(
        map(
            lambda pair: pair[0],
            filter(
                lambda pair: pair[1] in seen,
                map(
                    lambda n: (
                        str(n.get("id") or "").strip().lower(),
                        str(n.get("parent_id") or n.get("parentId") or n.get("parent") or "").strip().lower(),
                    ),
                    org_nodes,
                ),
            ),
        )
    )
    return sorted(list(set(acc + step)))

def expand_org_descendants(root_nodes: list[str], org_nodes: list[dict]) -> list[str]:
    seed = list(map(lambda n: str(n or "").strip().lower(), filter(bool, root_nodes)))
    pairs = list(map(lambda n: (str(n.get("id") or "").strip().lower(), str(n.get("parent_id") or n.get("parentId") or n.get("parent") or "").strip().lower()), org_nodes))
    expanded = reduce(lambda acc, _: _expand_org_step(acc, org_nodes), range(len(org_nodes) + 1), seed)
    return sorted(list(set(expanded)))

def _grant_role_keys(grant: dict) -> list[str]:
    roles = list(filter(bool, map(lambda r: str(r or "").strip().lower(), list(grant.get("roles") or []) + [str(grant.get("role") or "")])))
    return sorted(list(set(roles)))

def _role_permissions(role_key: str, roles: list[dict]) -> list[str]:
    key = str(role_key or "").strip().lower()
    matches = list(filter(lambda r: bool(str(r.get("id") or "").strip().lower() == key or str(r.get("name") or "").strip().lower() == key), roles))
    perms = list(map(lambda r: list(r.get("permissions") or []), matches))
    return sorted(set(filter(bool, reduce(lambda a, b: a + b, perms, []))))

def _grant_permissions(grant: dict, roles: list[dict]) -> list[str]:
    keys = _grant_role_keys(grant)
    return sorted(set(reduce(lambda a, b: a + b, list(map(lambda k: _role_permissions(k, roles), keys)), [])))

def resolve_principal_permissions(user_id: str, grants: list[dict], roles: list[dict]) -> list[str]:
    uid = str(user_id or "").strip().lower()
    matching = list(filter(lambda g: str(g.get("user") or "").strip().lower() == uid, grants))
    per_grant = list(map(lambda g: _grant_permissions(g, roles), matching))
    return sorted(set(reduce(lambda a, b: a + b, per_grant, [])))

def _subtree_resources(nodes: list[str], resources: list[dict], org_nodes: list[dict]) -> list[str]:
    allowed = set(expand_org_descendants(nodes, org_nodes))
    matched = filter(lambda r: str(r.get("orgNode") or r.get("org_node") or "").strip().lower() in allowed, resources)
    return sorted(set(filter(bool, map(lambda r: str(r.get("id") or "").strip(), matched))))

def resolve_grant_resources(user_id: str, grant: dict, resources: list[dict], org_nodes: list[dict]) -> list[str] | dict:
    uid = str(user_id or "").strip().lower()
    reach = dict(grant.get("reach") or {})
    rtype = str(reach.get("type") or "").strip().lower()
    HANDLERS = {
        "root": lambda: sorted(set(filter(bool, map(lambda r: str(r.get("id") or "").strip(), resources)))),
        "subtree": lambda: _subtree_resources(reach.get("nodes") or [], resources, org_nodes),
        "owned": lambda: sorted(set(filter(bool, map(lambda r: str(r.get("id") or "").strip(), filter(lambda r: uid in list(map(lambda o: str(o or "").strip().lower(), r.get("owners") or [])), resources))))),
        "assigned": lambda: sorted(set(filter(bool, map(lambda r: str(r.get("id") or "").strip(), filter(lambda r: uid in list(map(lambda a: str(a or "").strip().lower(), r.get("assigned") or [])), resources))))),
        "workspace": lambda: (lambda allowed_ws: sorted(set(filter(bool, map(lambda r: str(r.get("id") or "").strip(), filter(lambda r: str(r.get("workspace") or "").strip().lower() in allowed_ws, resources))))))(set(filter(bool, map(lambda w: str(w or "").strip().lower(), reach.get("workspaces") or [])))),
    }
    return {True: lambda: HANDLERS[rtype](), False: lambda: _no_match_fault("resolve_grant_resources", "reach.type", sorted(reach_kinds), rtype)}[rtype in HANDLERS]()

def resolve_reachable_resources(user_id: str, grants: list[dict], roles: list[dict], resources: list[dict], org_nodes: list[dict], required_permission: str) -> dict:
    uid = str(user_id or "").strip().lower()
    req = str(required_permission or "").strip()
    matching = list(filter(lambda g: str(g.get("user") or "").strip().lower() == uid and (not req or req in _grant_permissions(g, roles)), grants))
    results = list(map(lambda g: resolve_grant_resources(uid, g, resources, org_nodes), matching))
    failed = next(filter(lambda r: is_fault(r), results), None)
    return {
        True: lambda: failed,
        False: lambda: {"ok": True, "user_id": uid, "resource_ids": sorted(set(reduce(lambda a, b: a + list(b or []), results, [])))},
    }[failed is not None]()

def guard_route(principal: dict, user_permissions: list[str], required_permission: str, when_denied: str) -> dict:
    st = check_user_status(str(principal.get("status") or "active"))
    req = str(required_permission or "").strip()
    perm_set = frozenset(filter(bool, map(lambda p: str(p or "").strip(), user_permissions)))
    wd = str(when_denied or "redirect_home").strip().lower()
    checks = (
        (is_fault(st), lambda: st),
        (not req or req in perm_set, lambda: {"ok": True, "allowed": True, "action": "allow", "required_permission": req}),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    HANDLERS = {
        "redirect_home": lambda: {"ok": True, "allowed": False, "action": "redirect_home", "required_permission": req},
        "deny_403": lambda: {"ok": True, "allowed": False, "action": "deny_403", "required_permission": req},
        "403": lambda: {"ok": True, "allowed": False, "action": "deny_403", "required_permission": req},
    }
    return {
        True: lambda: failed[1](),
        False: lambda: {True: lambda: HANDLERS[wd](), False: lambda: _no_match_fault("guard_route", "whenDenied", sorted(page_denied_actions), wd)}[wd in HANDLERS](),
    }[failed is not None]()

def guard_mutation(principal: dict, grant: dict, user_permissions: list[str], required_permission: str, access_mode: str) -> dict:
    st = check_user_status(str(principal.get("status") or "active"))
    req = str(required_permission or "").strip()
    perm_set = frozenset(filter(bool, map(lambda p: str(p or "").strip(), user_permissions)))
    mode = str(access_mode or "").strip().lower()
    rtype = str((grant.get("reach") or {}).get("type") or "").strip().lower()
    checks = (
        (is_fault(st), lambda: st),
        (bool(req) and req not in perm_set, lambda: _access_fault("guard_mutation", "permission_denied", f"missing required permission {req!r}", {"required_permission": req})),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    HANDLERS = {
        "read": lambda: {True: lambda: {"ok": True, "allowed": True, "access_mode": mode, "reach_type": rtype}, False: lambda: _no_match_fault("guard_mutation", "reach.type", sorted(reach_kinds), rtype)}[rtype in reach_kinds](),
        "mutate_owned": lambda: {True: lambda: {"ok": True, "allowed": True, "access_mode": mode, "reach_type": rtype}, False: lambda: _access_fault("guard_mutation", "reach_insufficient", f"mutate_owned requires root/subtree/owned reach, received {rtype!r}", {"access_mode": "mutate_owned", "reach_type": rtype})}[rtype in ("root", "subtree", "owned")](),
        "manage_root": lambda: {True: lambda: {"ok": True, "allowed": True, "access_mode": mode, "reach_type": rtype}, False: lambda: _access_fault("guard_mutation", "reach_insufficient", f"manage_root requires root reach, received {rtype!r}", {"access_mode": "manage_root", "reach_type": rtype})}[rtype == "root"](),
    }
    return {True: lambda: failed[1](), False: lambda: {True: lambda: HANDLERS[mode](), False: lambda: _no_match_fault("guard_mutation", "access_mode", sorted(access_modes), mode)}[mode in HANDLERS]()}[failed is not None]()

def verify_live_grants(session_grants_version: int, live_principal: dict) -> dict:
    st = check_user_status(str(live_principal.get("status") or "active"))
    live_ver = int(live_principal.get("grants_version") or 0)
    sess_ver = int(session_grants_version or 0)
    failed = next(filter(lambda p: p[0], ((is_fault(st), lambda: st), (live_ver != sess_ver, lambda: _access_fault("verify_live_grants", "grants_version_stale", f"expected grants_version {live_ver}, received {sess_ver}", {"expected": live_ver, "received": sess_ver})))), None)
    return {True: lambda: failed[1](), False: lambda: {"ok": True, "valid": True, "grants_version": live_ver}}[failed is not None]()

def filter_records_by_resources(records: list[dict], reachable_resource_ids: list[str], selected_resource_id: str, resource_key: str) -> list[dict]:
    rkey = str(resource_key or "resourceId").strip() or "resourceId"
    has_key = any(map(lambda r: bool(str(r.get(rkey) or "").strip()), records))
    allowed = frozenset(filter(bool, map(lambda b: str(b or "").strip().lower(), reachable_resource_ids)))
    sel = str(selected_resource_id or "").strip().lower()
    effective = {True: lambda: frozenset((sel,)), False: lambda: allowed}[bool(sel) and (sel in allowed)]()
    return {True: lambda: list(records), False: lambda: list(filter(lambda r: str(r.get(rkey) or "").strip().lower() in effective, records))}[not has_key]()
