from honest_shell.domain import _fault, _no_match_workspace_side, _no_match_view_state, filter_accessible_routes, evaluate_staleness, resolve_view_shell, is_menu_entry_allowed, _keep_menu_group, filter_single_menu_entry, filter_menu_entries, _resolve_shell_staleness, build_shell_context


def test__fault():
    assert _fault('c', 'm') == {'is_err': True, 'code': 'c', 'message': 'm'}


def test__no_match_workspace_side():
    res = _no_match_workspace_side('bad')
    assert res['is_err'] is True and res['code'] == 'workspace_side_invalid' and 'bad' in res['message']


def test__no_match_view_state():
    res = _no_match_view_state('weird')
    assert res['is_err'] is True and res['code'] == 'view_state_invalid' and 'weird' in res['message']


def test_filter_accessible_routes():
    rts = [{'path': '/v', 'side': 'primary', 'required_permission': 'view'}]
    assert filter_accessible_routes(rts, ['view'], 'primary') == {'active_side': 'primary', 'routes': rts, 'count': 1}
    assert filter_accessible_routes(rts, 'preview-only', 'primary')['code'] == 'permissions_invalid'
    assert filter_accessible_routes(None, ['view'], 'primary')['code'] == 'routes_invalid'
    assert filter_accessible_routes(rts, ['view'], 'unknown')['code'] == 'workspace_side_invalid'


def test_evaluate_staleness():
    assert evaluate_staleness(1, 3) == {'stale': True, 'delta': 2, 'banner': 'New updates. Refresh to see them.'}
    assert evaluate_staleness(3, 3) == {'stale': False, 'delta': 0, 'banner': ''}
    assert evaluate_staleness(None, 3)['code'] == 'invalid_version'
    assert evaluate_staleness(-1, 3)['code'] == 'invalid_version'
    assert evaluate_staleness(1, -1)['code'] == 'invalid_version'


def test_resolve_view_shell():
    assert resolve_view_shell('loading', '') == {'state': 'loading', 'show_content': False, 'can_retry': False, 'error_code': ''}
    assert resolve_view_shell('ready', None) == {'state': 'ready', 'show_content': True, 'can_retry': False, 'error_code': ''}
    assert resolve_view_shell('empty', '') == {'state': 'empty', 'show_content': False, 'can_retry': False, 'error_code': ''}
    assert resolve_view_shell('error', 'E1') == {'state': 'error', 'show_content': False, 'can_retry': True, 'error_code': 'E1'}
    assert resolve_view_shell('bad', '')['code'] == 'view_state_invalid'
    assert resolve_view_shell('ready', 123)['code'] == 'error_code_invalid'


def test_is_menu_entry_allowed():
    assert is_menu_entry_allowed({'label': 'A', 'route': '/a', 'requires': {'permission': 'p1'}}, ['p1', 'p2'], {'/a': 'p2'}) is True
    assert is_menu_entry_allowed({'label': 'A', 'route': '/a'}, ['p1'], {'/a': 'p2'}) is False
    assert is_menu_entry_allowed(None, ['p1'], {}) is False
    assert is_menu_entry_allowed({'label': 'A'}, 'p1', {}) is False


def test__keep_menu_group():
    g = {'label': 'G', 'entries': [{'label': 'C1', 'route': '/c1'}]}
    assert _keep_menu_group(g, [{'label': 'C1', 'route': '/c1'}], ['p1'], {'/c1': 'p1'}) == g
    assert _keep_menu_group(g, [], [], {}) == {}


def test_filter_single_menu_entry():
    grp = {'label': 'G', 'entries': [{'label': 'C1', 'route': '/c1'}, {'label': 'C2', 'route': '/c2'}]}
    assert filter_single_menu_entry(grp, ['p1'], {'/c1': 'p1', '/c2': 'p2'}) == {'label': 'G', 'entries': [{'label': 'C1', 'route': '/c1'}]}
    assert filter_single_menu_entry(grp, [], {'/c1': 'p1', '/c2': 'p2'}) == {}
    assert filter_single_menu_entry({'label': 'Leaf', 'route': '/x'}, ['p1'], {'/x': 'p1'}) == {'label': 'Leaf', 'route': '/x'}
    assert filter_single_menu_entry(None, [], {}) == {}


def test_filter_menu_entries():
    res = filter_menu_entries([{'label': 'A', 'route': '/a'}, {'label': 'B', 'route': '/b'}], ['p1'], {'/a': 'p1', '/b': 'p2'})
    assert res == [{'label': 'A', 'route': '/a'}]
    assert filter_menu_entries(None, [], {}) == []


def test__resolve_shell_staleness():
    assert _resolve_shell_staleness({}) == {'stale': False, 'delta': 0, 'banner': ''}
    assert _resolve_shell_staleness({'client_version': 1, 'server_version': 2})['stale'] is True
    assert _resolve_shell_staleness({'client_version': -1, 'server_version': 2})['code'] == 'invalid_version'


def test_build_shell_context():
    ok = build_shell_context({'routes': [], 'granted_permissions': ['view'], 'active_side': 'primary', 'view_state': 'ready'})
    assert ok['stale'] is False and ok['view']['state'] == 'ready'
    ok2 = build_shell_context({'routes': [], 'granted_permissions': ['view'], 'active_side': 'primary', 'view_state': 'ready', 'client_version': 1, 'server_version': 2})
    assert ok2['stale'] is True
    assert build_shell_context(None)['code'] == 'request_invalid'
    assert build_shell_context({'is_err': True, 'code': 'up', 'message': 'm'})['code'] == 'up'
    assert build_shell_context({'routes': [], 'granted_permissions': 'bad', 'active_side': 'primary', 'view_state': 'ready'})['code'] == 'permissions_invalid'
    assert build_shell_context({'routes': [], 'granted_permissions': [], 'active_side': 'primary', 'view_state': 'ready', 'client_version': -1, 'server_version': 2})['code'] == 'invalid_version'

