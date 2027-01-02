from collections.abc import Mapping, Sequence
from honest_type import is_fault

workspace_sides = frozenset(('primary', 'secondary', 'admin'))
view_states = frozenset(('loading', 'ready', 'empty', 'error'))

_is_mapping = lambda value: isinstance(value, Mapping)
_is_str = lambda value: isinstance(value, str)
_is_int = lambda value: isinstance(value, int) and not isinstance(value, bool)
_is_list_like = lambda value: isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray))

def _fault(code: str, message: str) -> dict:
    return {"is_err": True, "code": code, "message": message}

def _no_match_workspace_side(side: any) -> dict:
    return _fault("workspace_side_invalid", f"filter_accessible_routes: expected side in {sorted(workspace_sides)!r}, received {side!r}")

def _no_match_view_state(state: any) -> dict:
    return _fault("view_state_invalid", f"resolve_view_shell: expected state in {sorted(view_states)!r}, received {state!r}")

def filter_accessible_routes(routes: any, granted_permissions: any, active_side: any) -> dict:
    checked_routes = (
        lambda: _fault("routes_invalid", "filter_accessible_routes: expected non-empty list-like routes"),
        lambda: _is_list_like(routes) and all(map(_is_mapping, routes)),
    )
    checked_perms = (
        lambda: _fault("permissions_invalid", "filter_accessible_routes: expected non-empty list-like granted_permissions of str"),
        lambda: _is_list_like(granted_permissions) and all(map(_is_str, granted_permissions)),
    )
    failed = next(
        filter(
            lambda p: p[0],
            (
                (not checked_routes[1](), checked_routes[0]),
                (not checked_perms[1](), checked_perms[0]),
                (not _is_str(active_side) or active_side not in workspace_sides, lambda: _no_match_workspace_side(active_side)),
            ),
        ),
        None,
    )
    return {
        True: lambda: failed[1](),
        False: lambda: {
            "active_side": active_side,
            "routes": list(filter(lambda r: r.get("side") == active_side and r.get("required_permission") in frozenset(granted_permissions), routes)),
            "count": len(routes),
        },
    }[failed is not None]()

def evaluate_staleness(client_version: any, server_version: any) -> dict:
    checks = (
        (not _is_int(client_version) or client_version < 0, lambda: _fault("invalid_version", "evaluate_staleness: expected non-negative int client_version")),
        (not _is_int(server_version) or server_version < 0, lambda: _fault("invalid_version", "evaluate_staleness: expected non-negative int server_version")),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: {
            "stale": server_version > client_version,
            "delta": max(0, server_version - client_version),
            "banner": ("New updates. Refresh to see them." * (server_version > client_version)),
        },
    }[failed is not None]()

def resolve_view_shell(state: any, error_code: any) -> dict:
    checks = (
        (not _is_str(state) or state not in view_states, lambda: _no_match_view_state(state)),
        (error_code is not None and not _is_str(error_code), lambda: _fault("error_code_invalid", "resolve_view_shell: expected error_code as None or str")),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: {
            "state": state,
            "show_content": state == "ready",
            "can_retry": state == "error",
            "error_code": str(error_code or ""),
        },
    }[failed is not None]()

def is_menu_entry_allowed(entry: any, granted_permissions: any, route_permissions: any) -> bool:
    is_entry = _is_mapping(entry)
    is_perms = _is_list_like(granted_permissions)
    is_route_map = _is_mapping(route_permissions)
    return {
        True: lambda: False,
        False: lambda: (
            lambda perm_set, own_req, route_key, route_req: (
                bool((own_req == "" or own_req in perm_set) and (route_req == "" or route_req in perm_set))
            )
        )(
            frozenset(map(lambda p: p.strip(), filter(_is_str, granted_permissions))),
            str(({True: lambda: entry.get("requires") or {}, False: lambda: {}})[is_entry]().get("permission") or "").strip(),
            str(entry.get("route") or "").strip(),
            str(route_permissions.get(str(entry.get("route") or "").strip()) or "").strip(),
        ),
    }[not (is_entry and is_perms and is_route_map)]()

def _keep_menu_group(entry: dict, visible_children: list, granted_permissions: list, route_permissions: dict) -> dict:
    own_ok = is_menu_entry_allowed({**entry, "route": ""}, granted_permissions, route_permissions)
    self_ok = is_menu_entry_allowed(entry, granted_permissions, route_permissions)
    has_route = bool(str(entry.get("route") or "").strip())
    keep = own_ok and (bool(visible_children) or (has_route and self_ok))
    return {True: lambda: {**entry, "entries": visible_children}, False: lambda: {}}[keep]()

def filter_single_menu_entry(entry: any, granted_permissions: any, route_permissions: any) -> dict:
    d = {True: lambda: entry, False: lambda: {}}[_is_mapping(entry)]()
    raw_ch = d.get("entries")
    children = {True: lambda: list(raw_ch), False: lambda: []}[_is_list_like(raw_ch)]()
    vis = list(filter(lambda c: is_menu_entry_allowed(c, granted_permissions, route_permissions), children))
    return {True: lambda: {}, False: lambda: {True: lambda: _keep_menu_group(d, vis, granted_permissions, route_permissions), False: lambda: {True: lambda: d, False: lambda: {}}[is_menu_entry_allowed(d, granted_permissions, route_permissions)]()}[bool(children)]()}[not _is_mapping(entry)]()

def filter_menu_entries(entries: any, granted_permissions: any, route_permissions: any) -> list[dict]:
    items = {True: lambda: list(entries), False: lambda: []}[_is_list_like(entries)]()
    return list(filter(bool, map(lambda e: filter_single_menu_entry(e, granted_permissions, route_permissions), items)))

def _resolve_shell_staleness(req: dict) -> dict:
    cv = req.get("client_version")
    sv = req.get("server_version")
    return {True: lambda: {"stale": False, "delta": 0, "banner": ""}, False: lambda: evaluate_staleness(cv, sv)}[cv is None and sv is None]()

def build_shell_context(request: any) -> dict:
    req = {True: lambda: request, False: lambda: {}}[_is_mapping(request)]()
    routes = {True: lambda: [], False: lambda: req.get("routes")}[req.get("routes") is None]()
    perms = {True: lambda: [], False: lambda: req.get("granted_permissions")}[req.get("granted_permissions") is None]()
    nav = filter_accessible_routes(routes, perms, req.get("active_side"))
    stale = _resolve_shell_staleness(req)
    shell = resolve_view_shell(req.get("view_state"), req.get("error_code"))
    menus = filter_menu_entries(req.get("menus"), perms, req.get("route_permissions"))
    checks = ((_is_mapping(request) and is_fault(request), lambda: request), (not _is_mapping(request), lambda: _fault("request_invalid", "build_shell_context: expected mapping request")), (is_fault(nav), lambda: nav), (is_fault(stale), lambda: stale), (is_fault(shell), lambda: shell))
    failed = next(filter(lambda p: p[0], checks), None)
    return {True: lambda: failed[1](), False: lambda: {"active_side": nav["active_side"], "routes": nav["routes"], "route_count": nav["count"], "menus": menus, "stale": stale["stale"], "banner": stale["banner"], "view": shell}}[failed is not None]()
