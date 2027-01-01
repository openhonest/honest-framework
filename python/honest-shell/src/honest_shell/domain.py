from honest_type import is_fault

workspace_sides = frozenset(('primary', 'secondary', 'admin'))
view_states = frozenset(('loading', 'ready', 'empty', 'error'))

def _no_match_workspace_side(side: str) -> dict:
    return {
        "code": "workspace_side_invalid",
        "message": f"filter_accessible_routes: expected side in ('primary', 'secondary', 'admin'), received {side!r}",
    }

def _no_match_view_state(state: str) -> dict:
    return {
        "code": "view_state_invalid",
        "message": f"resolve_view_shell: expected state in ('loading', 'ready', 'empty', 'error'), received {state!r}",
    }

def filter_accessible_routes(routes: list[dict], granted_permissions: list[str], active_side: str) -> dict:
    checks = (
        (active_side not in workspace_sides, lambda: _no_match_workspace_side(active_side)),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    allowed = list(filter(lambda r: r.get("side") == active_side and r.get("required_permission") in granted_permissions, routes))
    return {
        True: lambda: failed[1](),
        False: lambda: {"active_side": active_side, "routes": allowed, "count": len(allowed)},
    }[failed is not None]()

def evaluate_staleness(client_version: int, server_version: int) -> dict:
    checks = (
        (client_version < 0, lambda: {"code": "invalid_version", "message": f"evaluate_staleness: client_version must be non-negative, received {client_version}"}),
        (server_version < 0, lambda: {"code": "invalid_version", "message": f"evaluate_staleness: server_version must be non-negative, received {server_version}"}),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: {"stale": server_version > client_version, "delta": max(0, server_version - client_version), "banner": ("New updates. Refresh to see them." * (server_version > client_version))},
    }[failed is not None]()

def resolve_view_shell(state: str, error_code: str) -> dict:
    views = {
        "loading": {"state": "loading", "show_content": False, "can_retry": False, "error_code": ""},
        "ready": {"state": "ready", "show_content": True, "can_retry": False, "error_code": ""},
        "empty": {"state": "empty", "show_content": False, "can_retry": False, "error_code": ""},
        "error": {"state": "error", "show_content": False, "can_retry": True, "error_code": error_code},
    }
    return {True: lambda: views[state], False: lambda: _no_match_view_state(state)}[state in views]()

def is_menu_entry_allowed(entry: dict, granted_permissions: list, route_permissions: dict) -> bool:
    perm_set = frozenset(map(lambda p: str(p or "").strip(), granted_permissions))
    req_obj = entry.get("requires") or {}
    own_req = str(req_obj.get("permission") or "").strip()
    route_key = str(entry.get("route") or "").strip()
    route_req = str(route_permissions.get(route_key) or "").strip()
    return bool((own_req == "" or own_req in perm_set) and (route_req == "" or route_req in perm_set))

def filter_single_menu_entry(entry: dict, granted_permissions: list, route_permissions: dict) -> dict:
    children = list(entry.get("entries") or [])
    has_children = bool(children)
    visible_children = list(filter(lambda c: is_menu_entry_allowed(c, granted_permissions, route_permissions), children))
    own_ok = is_menu_entry_allowed({**entry, "route": ""}, granted_permissions, route_permissions)
    self_ok = is_menu_entry_allowed(entry, granted_permissions, route_permissions)
    keep_group = own_ok and (bool(visible_children) or (bool(str(entry.get("route") or "").strip()) and self_ok))
    return {
        True: lambda: {True: lambda: {**entry, "entries": visible_children}, False: lambda: {}}[keep_group](),
        False: lambda: {True: lambda: entry, False: lambda: {}}[self_ok](),
    }[has_children]()

def filter_menu_entries(entries: list[dict], granted_permissions: list[str], route_permissions: dict) -> list[dict]:
    return list(filter(bool, map(lambda e: filter_single_menu_entry(e, granted_permissions, route_permissions), entries)))

def build_shell_context(request: dict) -> dict:
    nav = filter_accessible_routes(request.get("routes") or [], request.get("granted_permissions") or [], request.get("active_side") or "")
    stale = evaluate_staleness(request.get("client_version"), request.get("server_version"))
    shell = resolve_view_shell(request.get("view_state") or "", request.get("error_code") or "")
    menus = filter_menu_entries(request.get("menus") or [], request.get("granted_permissions") or [], request.get("route_permissions") or {})
    failed = next(filter(is_fault, (nav, stale, shell)), None)
    return {
        True: lambda: failed,
        False: lambda: {
            "active_side": nav["active_side"],
            "routes": nav["routes"],
            "route_count": nav["count"],
            "menus": menus,
            "stale": stale["stale"],
            "banner": stale["banner"],
            "view": shell,
        },
    }[failed is not None]()
