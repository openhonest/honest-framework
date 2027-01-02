from honest_access.domain import _no_match_fault, _access_fault, check_user_status, resolve_start_route, _expand_org_step, expand_org_descendants, _grant_role_keys, _role_permissions, _grant_permissions, resolve_principal_permissions, _subtree_resources, resolve_grant_resources, _matching_user_grants, resolve_reachable_resources, _resolve_denied_action, guard_route, _check_mutation_reach, guard_mutation, verify_live_grants, filter_records_by_resources


def test__no_match_fault():
    res = _no_match_fault('f', 'k', ['a'], 'z')
    assert res['is_err'] is True and res['code'] == 'no_match'


def test__access_fault():
    res = _access_fault('f', 'denied', 'nope', {'x': 1})
    assert res['is_err'] is True and res['code'] == 'denied' and res['detail']['x'] == 1


def test_check_user_status():
    assert check_user_status('active') == {'ok': True, 'status': 'active'}
    assert check_user_status('inactive')['code'] == 'account_inactive'
    assert check_user_status('archived')['code'] == 'account_archived'
    assert check_user_status('weird')['code'] == 'no_match'
    assert check_user_status(None)['code'] == 'no_match'


def test_resolve_start_route():
    assert resolve_start_route({'startRoute': 'home'}, '/') == '/home'
    assert resolve_start_route({}, '/fallback') == '/fallback'
    assert resolve_start_route(None, None) == '/'


def test__expand_org_step():
    assert _expand_org_step(['r1'], [{'id': 'c1', 'parent_id': 'r1'}, {'id': 'c2', 'parentId': 'r1'}, {'id': 'c3', 'parent': 'r1'}]) == ['c1', 'c2', 'c3', 'r1']


def test_expand_org_descendants():
    assert expand_org_descendants(['r1'], [{'id': 'c1', 'parent_id': 'r1'}, {'id': 'g1', 'parent_id': 'c1'}]) == ['c1', 'g1', 'r1']
    assert expand_org_descendants(None, None) == []


def test__grant_role_keys():
    assert _grant_role_keys({'role': 'Admin', 'roles': ['Editor']}) == ['admin', 'editor']
    assert _grant_role_keys(None) == []


def test__role_permissions():
    assert _role_permissions('admin', [{'id': 'admin', 'permissions': ['p2', 'p1']}]) == ['p1', 'p2']
    assert _role_permissions('advisor', [{'id': 'r-adv', 'name': 'Advisor', 'permissions': ['view_book']}]) == ['view_book']
    assert _role_permissions(None, None) == []


def test__grant_permissions():
    assert _grant_permissions({'role': 'admin'}, [{'id': 'admin', 'permissions': ['p1']}]) == ['p1']


def test_resolve_principal_permissions():
    assert resolve_principal_permissions('u1', [{'user': 'u1', 'role': 'admin'}], [{'id': 'admin', 'permissions': ['p1']}]) == ['p1']
    assert resolve_principal_permissions(None, None, None) == []


def test__subtree_resources():
    assert _subtree_resources(['r1'], [{'id': 'b1', 'orgNode': 'c1'}], [{'id': 'c1', 'parent_id': 'r1'}]) == ['b1']
    assert _subtree_resources(None, None, None) == []


def test_resolve_grant_resources():
    res = [{'id': 'b1', 'owners': ['u1'], 'assigned': ['u2'], 'orgNode': 'r1', 'workspace': 'w1'}]
    assert resolve_grant_resources('u1', {'reach': {'type': 'root'}}, res, []) == ['b1']
    assert resolve_grant_resources('u1', {'reach': {'type': 'subtree', 'nodes': ['r1']}}, res, []) == ['b1']
    assert resolve_grant_resources('u1', {'reach': {'type': 'owned'}}, res, []) == ['b1']
    assert resolve_grant_resources('u2', {'reach': {'type': 'assigned'}}, res, []) == ['b1']
    assert resolve_grant_resources('u1', {'reach': {'type': 'workspace', 'workspaces': ['w1']}}, res, []) == ['b1']
    assert resolve_grant_resources('u1', {'reach': {'type': 'bad'}}, res, [])['code'] == 'no_match'
    assert resolve_grant_resources(None, None, None, None)['code'] == 'no_match'


def test__matching_user_grants():
    gs = [{'user': 'u1', 'role': 'r'}]
    rs = [{'id': 'r', 'permissions': ['p1']}]
    assert len(_matching_user_grants('u1', gs, rs, 'p1')) == 1
    assert _matching_user_grants('u1', None, rs, 'p1') == []


def test_resolve_reachable_resources():
    ok = resolve_reachable_resources('u1', [{'user': 'u1', 'role': 'r', 'reach': {'type': 'root'}}], [{'id': 'r', 'permissions': ['p1']}], [{'id': 'b1'}], [], 'p1')
    assert ok == {'ok': True, 'user_id': 'u1', 'resource_ids': ['b1']}
    bad = resolve_reachable_resources('u1', [{'user': 'u1', 'role': 'r', 'reach': {'type': 'bad'}}], [{'id': 'r', 'permissions': ['p1']}], [{'id': 'b1'}], [], 'p1')
    assert bad['code'] == 'no_match'
    assert resolve_reachable_resources(None, None, None, None, None, None)['resource_ids'] == []


def test__resolve_denied_action():
    assert _resolve_denied_action('p1', 'redirect_home')['action'] == 'redirect_home'
    assert _resolve_denied_action('p1', '403')['action'] == 'deny_403'
    assert _resolve_denied_action('p1', 'weird')['code'] == 'no_match'


def test_guard_route():
    assert guard_route({'status': 'active'}, ['p1'], 'p1', 'redirect_home')['allowed'] is True
    assert guard_route({'status': 'active'}, [], 'p1', 'redirect_home') == {'ok': True, 'allowed': False, 'action': 'redirect_home', 'required_permission': 'p1'}
    assert guard_route({'status': 'active'}, [], 'p1', '403')['action'] == 'deny_403'
    assert guard_route({'status': 'active'}, [], 'p1', 'weird')['code'] == 'no_match'
    assert guard_route({'status': 'inactive'}, ['p1'], 'p1', '403')['code'] == 'account_inactive'
    assert guard_route(None, None, None, None)['code'] == 'principal_invalid'


def test__check_mutation_reach():
    assert _check_mutation_reach('read', 'assigned')['allowed'] is True
    assert _check_mutation_reach('mutate_owned', 'assigned')['code'] == 'reach_insufficient'
    assert _check_mutation_reach('manage_root', 'owned')['code'] == 'reach_insufficient'
    assert _check_mutation_reach('bad', 'root')['code'] == 'no_match'


def test_guard_mutation():
    assert guard_mutation({'status': 'active'}, {'reach': {'type': 'root'}}, ['p1'], 'p1', 'manage_root')['allowed'] is True
    assert guard_mutation({'status': 'active'}, {'reach': {'type': 'owned'}}, ['p1'], 'p1', 'mutate_owned')['allowed'] is True
    assert guard_mutation({'status': 'active'}, {'reach': {'type': 'assigned'}}, ['p1'], 'p1', 'mutate_owned')['code'] == 'reach_insufficient'
    assert guard_mutation({'status': 'active'}, {'reach': {'type': 'owned'}}, ['p1'], 'p1', 'manage_root')['code'] == 'reach_insufficient'
    assert guard_mutation({'status': 'active'}, {'reach': {'type': 'assigned'}}, ['p1'], 'p1', 'read')['allowed'] is True
    assert guard_mutation({'status': 'active'}, {'reach': {'type': 'bad'}}, ['p1'], 'p1', 'read')['code'] == 'no_match'
    assert guard_mutation({'status': 'active'}, {'reach': {'type': 'root'}}, [], 'p1', 'read')['code'] == 'permission_denied'
    assert guard_mutation({'status': 'active'}, {'reach': {'type': 'root'}}, ['p1'], 'p1', 'bad')['code'] == 'no_match'
    assert guard_mutation(None, None, None, None, None)['code'] == 'principal_invalid'


def test_verify_live_grants():
    assert verify_live_grants(2, {'status': 'active', 'grants_version': 2}) == {'ok': True, 'valid': True, 'grants_version': 2}
    assert verify_live_grants(1, {'status': 'active', 'grants_version': 2})['code'] == 'grants_version_stale'
    assert verify_live_grants(None, {'status': 'active', 'grants_version': 2})['code'] == 'grants_version_invalid'
    assert verify_live_grants(1, None)['code'] == 'principal_invalid'


def test_filter_records_by_resources():
    recs = [{'id': '1', 'resourceId': 'b1'}, {'id': '2', 'resourceId': 'b2'}]
    assert filter_records_by_resources(recs, ['b1'], '', 'resourceId') == [{'id': '1', 'resourceId': 'b1'}]
    assert filter_records_by_resources(recs, ['b1', 'b2'], 'b2', 'resourceId') == [{'id': '2', 'resourceId': 'b2'}]
    assert filter_records_by_resources([{'id': '1'}], ['b1'], '', 'resourceId') == [{'id': '1'}]
    assert filter_records_by_resources(None, None, None, None) == []

