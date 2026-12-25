from honest_forms.domain import _no_match_field_kind, _no_match_save_status, _validate_one_field, validate_form_spec, compute_dirty_fields, _validate_field_value, validate_submission, resolve_submit_outcome, evaluate_form_workflow


def test_no_match_field_kind_unknown():
    res = _no_match_field_kind('slider')
    assert res['code'] == 'field_kind_invalid'
    assert 'message' in res and bool(res['message'])
    assert 'slider' in res['message']

def test_no_match_field_kind_blank():
    res = _no_match_field_kind('')
    assert res['code'] == 'field_kind_invalid'
    assert 'message' in res and bool(res['message'])
    assert '' in res['message']

def test_no_match_save_status_unknown():
    res = _no_match_save_status('mystery')
    assert res['code'] == 'save_status_invalid'
    assert 'message' in res and bool(res['message'])
    assert 'mystery' in res['message']

def test_validate_one_field_happy():
    state = {'fields': []}
    field = {'name': 'username', 'kind': 'text'}
    ok = _validate_one_field(state, field)
    assert ok['fields'][-1]['name'] == 'username'
    assert _validate_one_field({'code': 'bad-state'}, field) == {'code': 'bad-state'}

def test_validate_one_field_fault():
    bad = _validate_one_field({'fields': []}, {'name': '', 'kind': 'text'})
    assert bad['code'] == 'field_name_missing'
    assert 'name' in bad['message'].lower()
    unknown = _validate_one_field({'fields': []}, {'name': 'username', 'kind': 'slider'})
    assert unknown['code'] == 'field_kind_invalid'
    assert 'slider' in unknown['message'].lower()
    missing = _validate_one_field({'fields': []}, {'name': 'theme', 'kind': 'select'})
    assert missing['code'] == 'select_options_empty'
    assert 'theme' in missing['message'].lower()

def test_validate_form_spec_happy():
    res = validate_form_spec({'form_id': 'user_profile', 'fields': [{'name': 'username', 'kind': 'text', 'required': True}]})
    assert res['status'] == 'valid'
    assert len(res['fields']) == 1
    assert res['fields'][0]['name'] == 'username'

def test_validate_form_spec_fault():
    res = validate_form_spec({'form_id': '', 'fields': []})
    assert res['code'] == 'form_id_missing'
    assert 'form_id' in res['message'].lower()

def test_compute_dirty_fields_all_changed():
    res = compute_dirty_fields({'a': 'before', 'b': 2}, {'a': 'after', 'b': 3, 'c': True})
    assert sorted(res) == ['a', 'b', 'c']

def test_compute_dirty_fields_none_changed():
    res = compute_dirty_fields({'x': 'same', 'y': None}, {'x': 'same', 'y': None})
    assert res == []

def test_validate_field_value_required_and_email():
    field = {'name': 'email', 'kind': 'email', 'required': True}
    assert _validate_field_value({'values': {'email': ''}, 'errors': []}, field)['errors'][0]['code'] == 'required'
    bad = _validate_field_value({'values': {'email': 'oops'}, 'errors': []}, field)
    assert bad['errors'][0]['code'] == 'email_invalid'
    assert 'email' in bad['errors'][0]['message'].lower()
    assert _validate_field_value({'values': {'email': 'ok@example.com'}, 'errors': []}, field)['errors'] == []

def test_validate_field_value_select_and_number():
    field = {'name': 'size', 'kind': 'select', 'required': False, 'options': ['S', 'M', 'L']}
    assert _validate_field_value({'values': {'size': 'XL'}, 'errors': []}, field)['errors'][0]['code'] == 'option_invalid'
    assert _validate_field_value({'values': {'size': 'M'}, 'errors': []}, field)['errors'] == []
    num_field = {'name': 'age', 'kind': 'number', 'required': False}
    assert _validate_field_value({'values': {'age': 'one'}, 'errors': []}, num_field)['errors'][0]['code'] == 'number_invalid'
    assert _validate_field_value({'values': {'age': '42'}, 'errors': []}, num_field)['errors'] == []

def test_validate_submission_happy():
    spec = {'form_id': 'plant-1', 'fields': [{'name': 'tag', 'kind': 'text', 'required': True}]}
    val = validate_submission(spec, {'tag': 'A-1'})
    assert val['valid'] is True
    assert val['error_count'] == 0
    assert val['form_id'] == 'plant-1'

def test_validate_submission_fault():
    bad = validate_submission({'form_id': '', 'fields': []}, {})
    assert bad['code'] == 'form_id_missing'
    assert 'form_id' in bad['message'].lower()
    field_fault = validate_submission({'form_id': 'plant-1', 'fields': [{'name': '', 'kind': 'text'}]}, {})
    assert field_fault['code'] == 'field_name_missing'
    assert 'field' in field_fault['message'].lower()

def test_resolve_submit_outcome_happy():
    val_ok = {'valid': True, 'form_id': 'plant-1', 'errors': []}
    saved = resolve_submit_outcome(val_ok, {'status': 'saved'})
    assert saved['status'] == 'saved'
    assert saved['http_status'] == 200
    assert not saved['retryable']
    assert not saved['preserve_values']
    assert saved['errors'] == []
    conflict = resolve_submit_outcome(val_ok, {'status': 'conflict', 'errors': [{'field': 'tag', 'code': 'db_conflict', 'message': 'tag conflict'}]})
    assert conflict['status'] == 'conflict'
    assert conflict['http_status'] == 409
    assert not conflict['retryable']
    assert conflict['preserve_values']
    assert len(conflict['errors']) == 1
    retry = resolve_submit_outcome(val_ok, {'status': 'retryable_error', 'errors': [{'code': 'timeout', 'message': 'timeout'}]})
    assert retry['status'] == 'retryable_error'
    assert retry['http_status'] == 503
    assert retry['retryable']
    assert retry['preserve_values']
    rejected = resolve_submit_outcome(val_ok, {'status': 'rejected', 'errors': [{'field': 'tag', 'code': 'rejected', 'message': 'rejected'}]})
    assert rejected['status'] == 'rejected'
    assert rejected['http_status'] == 400
    assert not rejected['retryable']
    assert rejected['preserve_values']

def test_resolve_submit_outcome_fault():
    val_ok = {'valid': True, 'form_id': 'plant-1', 'errors': []}
    bad = resolve_submit_outcome(val_ok, {'status': "mystery"})
    assert bad['code'] == 'save_status_invalid'
    assert 'resolve_submit_outcome' in bad['message'].lower()
    assert "mystery" in bad['message'].lower()

def test_evaluate_form_workflow_happy():
    spec = {'form_id': 'user_profile', 'fields': [{'name': 'username', 'kind': 'text', 'required': True}]}
    val_ok = {'valid': True, 'form_id': 'user_profile', 'errors': [], 'error_count': 0}
    res = evaluate_form_workflow({'spec': spec, 'initial_values': {'username': 'alice'}, 'current_values': {'username': 'alice'}, 'save_outcome': {'status': 'saved'}})
    assert res['status'] == 'saved'
    assert res['http_status'] == 200
    assert res['form_id'] == 'user_profile'
    assert res['dirty_fields'] == []
    assert not res['is_dirty']
    assert res['error_count'] == 0

def test_evaluate_form_workflow_fault():
    bad_spec = {'form_id': '', 'fields': []}
    bad_val = {'valid': False, 'form_id': '', 'errors': [{'field': 'username', 'code': 'required', 'message': 'username is required'}], 'error_count': 1}
    res = evaluate_form_workflow({'spec': bad_spec, 'initial_values': {}, 'current_values': {'username': ''}, 'save_outcome': {'status': 'saved'}})
    assert res['code'] == 'form_id_missing'
    assert 'spec' in res['message'].lower()

def test_resolve_submit_outcome_mut_0_invalid():
    val = {'valid': False, 'errors': [{'field': 'sku', 'code': 'required', 'message': 'SKU is required'}]}
    res = resolve_submit_outcome(val, {'status': 'unknown'})
    assert res['status'] == 'invalid'
    assert res['http_status'] == 422
    assert res['retryable'] is False
    assert res['preserve_values'] is True
    assert res['errors'] == [{'field': 'sku', 'code': 'required', 'message': 'SKU is required'}]

def test_resolve_submit_outcome_mut_0_saved():
    val = {'valid': True}
    res = resolve_submit_outcome(val, {'status': 'saved'})
    assert res['status'] == 'saved'
    assert res['http_status'] == 200
    assert res['retryable'] is False
    assert res['preserve_values'] is False
    assert res['errors'] == []

def test_resolve_submit_outcome_mut_1_invalid():
    validation_result = {'valid': False, 'errors': ['error1']}
    save_outcome = {'status': 'invalid'}
    result = resolve_submit_outcome(validation_result, save_outcome)
    assert result == {
        'status': 'invalid',
        'http_status': 422,
        'retryable': False,
        'preserve_values': True,
        'errors': ['error1']
    }

def test_resolve_submit_outcome_mut_2_saved():
    validation_result = {'valid': True}
    save_outcome = {'status': 'saved'}
    result = resolve_submit_outcome(validation_result, save_outcome)
    assert result == {
        'status': 'saved',
        'http_status': 200,
        'retryable': False,
        'preserve_values': False,
        'errors': []
    }

def test_resolve_submit_outcome_mut_3_conflict():
    validation_result = {'valid': True}
    save_outcome = {'status': 'conflict', 'errors': ['error1']}
    result = resolve_submit_outcome(validation_result, save_outcome)
    assert result == {
        'status': 'conflict',
        'http_status': 409,
        'retryable': False,
        'preserve_values': True,
        'errors': ['error1']
    }

def test_resolve_submit_outcome_mut_4_retryable_error():
    validation_result = {'valid': True}
    save_outcome = {'status': 'retryable_error', 'errors': ['error1']}
    result = resolve_submit_outcome(validation_result, save_outcome)
    assert result == {
        'status': 'retryable_error',
        'http_status': 503,
        'retryable': True,
        'preserve_values': True,
        'errors': ['error1']
    }

def test_resolve_submit_outcome_mut_5_rejected():
    validation_result = {'valid': True}
    save_outcome = {'status': 'rejected', 'errors': ['error1']}
    result = resolve_submit_outcome(validation_result, save_outcome)
    assert result == {
        'status': 'rejected',
        'http_status': 400,
        'retryable': False,
        'preserve_values': True,
        'errors': ['error1']
    }

def test_validate_field_value_mut_0_required_and_email():
    before = {'values': {'email': 'bad'}, 'errors': []}
    assert _validate_field_value(before, {'name': 'email', 'kind': 'email', 'required': True}) == {'values': {'email': 'bad'}, 'errors': [{'field': 'email', 'code': 'email_invalid', 'message': 'email must be a valid email'}]}

def test_validate_field_value_mut_1_required_field():
    acc = {'values': {'name': ''}, 'errors': []}
    field = {'name': 'name', 'kind': 'text', 'required': True}
    result = _validate_field_value(acc, field)
    assert result == {'values': {'name': ''}, 'errors': [{'field': 'name', 'code': 'required', 'message': 'name is required'}]}

def test_validate_field_value_mut_1_email_invalid():
    acc = {'values': {'email': 'invalid'}, 'errors': []}
    field = {'name': 'email', 'kind': 'email', 'required': True}
    result = _validate_field_value(acc, field)
    assert result == {'values': {'email': 'invalid'}, 'errors': [{'field': 'email', 'code': 'email_invalid', 'message': 'email must be a valid email'}]}

def test_validate_field_value_mut_1_option_invalid():
    acc = {'values': {'status': 'unknown'}, 'errors': []}
    field = {'name': 'status', 'kind': 'select', 'required': True, 'options': ['active', 'inactive']}
    result = _validate_field_value(acc, field)
    assert result == {'values': {'status': 'unknown'}, 'errors': [{'field': 'status', 'code': 'option_invalid', 'message': 'status must be a valid option'}]}

def test_validate_field_value_mut_2_required():
    acc = {'values': {'name': ''}, 'errors': []}
    field = {'name': 'name', 'kind': 'text', 'required': True}
    result = _validate_field_value(acc, field)
    assert result['errors'][0]['field'] == 'name'
    assert result['errors'][0]['code'] == 'required'
    assert result['errors'][0]['message'] == 'name is required'

def test_validate_field_value_mut_2_email_invalid():
    acc = {'values': {'email': 'invalid'}, 'errors': []}
    field = {'name': 'email', 'kind': 'email', 'required': True}
    result = _validate_field_value(acc, field)
    assert result['errors'][0]['field'] == 'email'
    assert result['errors'][0]['code'] == 'email_invalid'
    assert result['errors'][0]['message'] == 'email must be a valid email'

def test_validate_field_value_mut_2_number_invalid():
    acc = {'values': {'number': 'abc'}, 'errors': []}
    field = {'name': 'number', 'kind': 'number', 'required': True}
    result = _validate_field_value(acc, field)
    assert result['errors'][0]['field'] == 'number'
    assert result['errors'][0]['code'] == 'number_invalid'
    assert result['errors'][0]['message'] == 'number must be numeric'

def test_validate_field_value_mut_2_option_invalid():
    acc = {'values': {'select': 'invalid'}, 'errors': []}
    field = {'name': 'select', 'kind': 'select', 'required': True, 'options': ['valid']}
    result = _validate_field_value(acc, field)
    assert result['errors'][0]['field'] == 'select'
    assert result['errors'][0]['code'] == 'option_invalid'
    assert result['errors'][0]['message'] == 'select must be a valid option'

def test_validate_field_value_mut_2_empty_text():
    acc = {'values': {'text': ''}, 'errors': []}
    field = {'name': 'text', 'kind': 'text', 'required': False}
    result = _validate_field_value(acc, field)
    assert result == acc

def test_validate_field_value_mut_2_whitespace_text():
    acc = {'values': {'text': '   '}, 'errors': []}
    field = {'name': 'text', 'kind': 'text', 'required': False}
    result = _validate_field_value(acc, field)
    assert result == acc

def test_validate_one_field_mut_0_valid_field():
    res = _validate_one_field({"code": "", "fields": [{"name": "a"}]}, {"name": "b", "kind": 'text'})
    assert len(res["fields"]) == 2
    assert res["fields"][1]["name"] == "b"
    assert res["code"] == ""

def test_validate_one_field_mut_0_fields_key():
    res = _validate_one_field({}, {"name": "x", "kind": 'text'})
    assert res["fields"] == [{"name": "x", "kind": 'text'}]

def test_validate_form_spec_mut_0_fields_missing():
    assert validate_form_spec({"form_id": "A", "fields": []})["code"] == "fields_empty"

def test_validate_form_spec_mut_0_folded_fields_key():
    assert validate_form_spec({"form_id": "A", "fields": [{"name": "x", "kind": "text", "required": True}]})["fields"][0]["name"] == "x"

def test_validate_form_spec_mut_1_empty_message():
    spec = {'form_id': '123', 'fields': []}
    result = validate_form_spec(spec)
    assert result == {
        "code": "fields_empty",
        "message": "validate_form_spec: expected non-empty fields list"
    }

def test_validate_form_spec_mut_1_empty_form_id():
    spec = {'form_id': '', 'fields': [{'name': 'field1', 'type': 'text'}]}
    result = validate_form_spec(spec)
    assert result == {
        "code": "form_id_missing",
        "message": "validate_form_spec: expected non-empty form_id"
    }

def test_validate_form_spec_mut_1_empty_fields_key():
    spec = {'form_id': '123'}
    result = validate_form_spec(spec)
    assert result == {
        "code": "fields_empty",
        "message": "validate_form_spec: expected non-empty fields list"
    }

def test_validate_form_spec_mut_1_non_empty_form_id():
    spec = {'form_id': '123', 'fields': []}
    result = validate_form_spec(spec)
    assert result == {
        "code": "fields_empty",
        "message": "validate_form_spec: expected non-empty fields list"
    }

def test_validate_submission_mut_0_valid():
    spec = {"form_id": "cooler", "fields": [{"name": "tag", "kind": "text", "required": True}]}
    assert validate_submission(spec, {"tag": "R-1"})["valid"] is True

def test_validate_submission_mut_0_invalid_and_fault():
    spec = {"form_id": "cooler", "fields": [{"name": "tag", "kind": "text", "required": True}]}
    val = validate_submission(spec, {})
    assert val["valid"] is False
    assert len(val["errors"]) == 1
    assert val["errors"][0]["field"] == "tag"
    assert val["errors"][0]["code"] == "required"
    assert "tag" in val["errors"][0]["message"]

def test_validate_field_value_close_0_numeric_boundaries():
    res = _validate_field_value({'values': {'amount': '-3.14'}, 'errors': []}, {'name': 'amount', 'kind': 'number', 'required': True})
    assert res['errors'] == []
    res = _validate_field_value({'values': {'amount': '1.2.3'}, 'errors': []}, {'name': 'amount', 'kind': 'number', 'required': False})
    assert len(res['errors']) == 1 and res['errors'][0]['code'] == 'number_invalid'
    res = _validate_field_value({'values': {'amount': 0}, 'errors': []}, {'name': 'amount', 'kind': 'number', 'required': True})
    assert res['errors'] == []

def test_validate_one_field_close_0_select_with_options():
    res = _validate_one_field({'fields': []}, {'name': 'role', 'kind': 'select', 'options': ['admin', 'member']})
    assert "code" not in res
    assert len(res["fields"]) == 1
    assert res["fields"][0]["options"] == ['admin', 'member']

def test_validate_one_field_close_0_email():
    res = _validate_one_field({'fields': []}, {'name': 'f1', 'kind': 'email'})
    assert 'code' not in res and len(res['fields']) == 1

def test_validate_one_field_close_0_number():
    res = _validate_one_field({'fields': []}, {'name': 'f1', 'kind': 'number'})
    assert 'code' not in res and len(res['fields']) == 1

def test_validate_one_field_close_0_checkbox():
    res = _validate_one_field({'fields': []}, {'name': 'f1', 'kind': 'checkbox'})
    assert 'code' not in res and len(res['fields']) == 1

def test_validate_one_field_close_0_date():
    res = _validate_one_field({'fields': []}, {'name': 'f1', 'kind': 'date'})
    assert 'code' not in res and len(res['fields']) == 1

def test_validate_one_field_close_0_textarea():
    res = _validate_one_field({'fields': []}, {'name': 'f1', 'kind': 'textarea'})
    assert 'code' not in res and len(res['fields']) == 1

def test_validate_one_field_close_0_select_valid_options():
    res = _validate_one_field({'fields': []}, {'name': 'role', 'kind': 'select', 'options': ['admin', 'member']})
    assert 'code' not in res and len(res['fields']) == 1 and res['fields'][0]['options'] == ['admin', 'member']

def test_evaluate_form_workflow_close_1_mut_1():
    request = {
        'spec': {'form_id': 'profile', 'fields': [{'name': 'username', 'kind': 'text', 'required': True}]},
        'initial_values': {'username': 'alice'},
        'current_values': {'username': 'bob'},
        'save_outcome': {'status': 'saved'}
    }
    res = evaluate_form_workflow(request)
    assert res['dirty_fields'] == ['username']
    assert res['is_dirty'] is True
    assert res['status'] == 'saved'

def test_evaluate_form_workflow_close_1_mut_2():
    request = {
        'spec': {'form_id': 'profile', 'fields': [{'name': 'username', 'kind': 'text', 'required': True}]},
        'current_values': {'username': 'alice'},
        'save_outcome': {'status': 'mystery'}
    }
    res = evaluate_form_workflow(request)
    assert res['code'] == 'save_status_invalid'
    assert 'mystery' in res['message']
