from functools import reduce
from honest_type import is_fault


# inherits: hd=python/honest-forms/honest-forms.hd::_no_match_field_kind -> feature=specs/features/honest-forms.feature::_no_match_field_kind -> test=python/honest-forms/conformance/test_honest_forms.py::test_no_match_field_kind_unknown
# hd: _no_match_field_kind
def _no_match_field_kind(kind: str) -> dict:
    return {
        "code": "field_kind_invalid",
        "message": f"validate_form_spec: expected field kind in ('text', 'email', 'number', 'select', 'checkbox', 'date', 'textarea'), received {kind!r}",
    }

# inherits: hd=python/honest-forms/honest-forms.hd::_no_match_save_status -> feature=specs/features/honest-forms.feature::_no_match_save_status -> test=python/honest-forms/conformance/test_honest_forms.py::test_no_match_save_status_unknown
# hd: _no_match_save_status
def _no_match_save_status(status: str) -> dict:
    return {
        "code": "save_status_invalid",
        "message": f"resolve_submit_outcome: expected save status in ('saved', 'conflict', 'retryable_error', 'rejected'), received {status!r}",
    }

# inherits: hd=python/honest-forms/honest-forms.hd::_validate_one_field -> feature=specs/features/honest-forms.feature::_validate_one_field -> test=python/honest-forms/conformance/test_honest_forms.py::test_validate_one_field_happy
# hd: _validate_one_field
def _validate_one_field(state: dict, field: dict) -> dict:
    rec = lambda: {
        "code": "field_name_missing",
        "message": "_validate_one_field: expected non-empty field name",
    }
    checks = (
        (bool(state.get("code")), lambda: state),
        (not bool(str(field.get("name") or "").strip()), rec),
        (
            str(field.get("kind") or "") not in ('text', 'email', 'number', 'select', 'checkbox', 'date', 'textarea'),
            lambda: _no_match_field_kind(str(field.get("kind") or "")),
        ),
        (
            str(field.get("kind") or "") == 'select' and not list(field.get("options") or []),
            lambda: {
                "code": "select_options_empty",
                "message": f"_validate_one_field: expected non-empty options list on select field {str(field.get('name') or '')!r}",
            },
        ),
    )
    failed = next(filter(lambda pair: pair[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: {
            **state,
            "fields": list(state.get("fields") or []) + [field],
        },
    }[failed is not None]()

# inherits: hd=python/honest-forms/honest-forms.hd::validate_form_spec -> feature=specs/features/honest-forms.feature::validate_form_spec -> test=python/honest-forms/conformance/test_honest_forms.py::test_validate_form_spec_happy
# hd: validate_form_spec
def validate_form_spec(spec: dict) -> dict:
    form_id = str(spec.get('form_id') or '').strip()
    fields = list(spec.get('fields') or [])
    checks = (
        (not bool(form_id), lambda: {"code": "form_id_missing", "message": "validate_form_spec: expected non-empty form_id"}),
        (not fields, lambda: {"code": "fields_empty", "message": "validate_form_spec: expected non-empty fields list"}),
    )
    failed = next(filter(lambda pair: pair[0], checks), None)
    folded = reduce(_validate_one_field, fields, {'fields': []})
    return {
        True: lambda: failed[1](),
        False: lambda: {
            True: lambda: folded,
            False: lambda: {
                "status": "valid",
                "form_id": form_id,
                "fields": list(folded.get("fields") or []),
            },
        }[is_fault(folded)](),
    }[failed is not None]()

# inherits: hd=python/honest-forms/honest-forms.hd::compute_dirty_fields -> feature=specs/features/honest-forms.feature::compute_dirty_fields -> test=python/honest-forms/conformance/test_honest_forms.py::test_compute_dirty_fields_all_changed
# hd: compute_dirty_fields
def compute_dirty_fields(initial_values: dict, current_values: dict) -> list:
    all_keys = set(initial_values.keys()) | set(current_values.keys())
    return sorted(filter(lambda k: initial_values.get(k) != current_values.get(k), all_keys))

# inherits: hd=python/honest-forms/honest-forms.hd::_validate_field_value -> feature=specs/features/honest-forms.feature::_validate_field_value -> test=python/honest-forms/conformance/test_honest_forms.py::test_validate_field_value_required_and_email
# hd: _validate_field_value
def _validate_field_value(acc: dict, field: dict) -> dict:
    name = str(field.get('name') or '')
    kind = str(field.get('kind') or '')
    required = bool(field.get('required'))
    options = list(field.get('options') or [])
    raw = acc['values'].get(name)
    text = {True: '', False: str(raw).strip()}[raw is None]
    checks = (
        (required and not text, lambda: {'field': name, 'code': 'required', 'message': f'{name} is required'}),
        (bool(text) and kind == 'email' and '@' not in text, lambda: {'field': name, 'code': 'email_invalid', 'message': f'{name} must be a valid email'}),
        (bool(text) and kind == 'number' and not text.removeprefix('-').replace('.', '', 1).isdigit(), lambda: {'field': name, 'code': 'number_invalid', 'message': f'{name} must be numeric'}),
        (bool(text) and kind == 'select' and text not in options, lambda: {'field': name, 'code': 'option_invalid', 'message': f'{name} must be a valid option'}),
    )
    failed = next(filter(lambda pair: pair[0], checks), None)
    return {
        True: lambda: {**acc, 'errors': list(acc['errors']) + [failed[1]()]},
        False: lambda: acc,
    }[failed is not None]()

# inherits: hd=python/honest-forms/honest-forms.hd::validate_submission -> feature=specs/features/honest-forms.feature::validate_submission -> test=python/honest-forms/conformance/test_honest_forms.py::test_validate_submission_happy
# hd: validate_submission
def validate_submission(spec: dict, values: dict) -> dict:
    checked = validate_form_spec(spec)
    return {
        True: lambda: checked,
        False: lambda: (
            lambda folded: {
                "valid": len(folded["errors"]) == 0,
                "errors": list(folded["errors"]),
                "form_id": checked["form_id"],
                "error_count": len(folded["errors"]),
            }
        )(reduce(_validate_field_value, checked["fields"], {"values": values, "errors": []})),
    }[is_fault(checked)]()

# inherits: hd=python/honest-forms/honest-forms.hd::resolve_submit_outcome -> feature=specs/features/honest-forms.feature::resolve_submit_outcome -> test=python/honest-forms/conformance/test_honest_forms.py::test_resolve_submit_outcome_happy
# hd: resolve_submit_outcome
def resolve_submit_outcome(validation_result: dict, save_outcome: dict) -> dict:
    invalid = not bool(validation_result.get('valid'))
    status = str(save_outcome.get('status') or '')
    handlers = {
        'saved': lambda: {'status': 'saved', 'http_status': 200, 'retryable': False, 'preserve_values': False, 'errors': []},
        'conflict': lambda: {'status': 'conflict', 'http_status': 409, 'retryable': False, 'preserve_values': True, 'errors': list(save_outcome.get('errors') or [])},
        'retryable_error': lambda: {'status': 'retryable_error', 'http_status': 503, 'retryable': True, 'preserve_values': True, 'errors': list(save_outcome.get('errors') or [])},
        'rejected': lambda: {'status': 'rejected', 'http_status': 400, 'retryable': False, 'preserve_values': True, 'errors': list(save_outcome.get('errors') or [])},
    }
    return {
        True: lambda: {'status': 'invalid', 'http_status': 422, 'retryable': False, 'preserve_values': True, 'errors': list(validation_result.get('errors') or [])},
        False: lambda: {True: lambda: handlers[status](), False: lambda: _no_match_save_status(status)}[status in handlers](),
    }[invalid]()

# inherits: hd=python/honest-forms/honest-forms.hd::evaluate_form_workflow -> feature=specs/features/honest-forms.feature::evaluate_form_workflow -> test=python/honest-forms/conformance/test_honest_forms.py::test_evaluate_form_workflow_happy
# hd: evaluate_form_workflow
def evaluate_form_workflow(request: dict) -> dict:
    spec = dict(request.get('spec') or {})
    initial_values = dict(request.get('initial_values') or {})
    current_values = dict(request.get('current_values') or {})
    save_outcome = dict(request.get('save_outcome') or {})
    validation = validate_submission(spec, current_values)
    dirty_fields = compute_dirty_fields(initial_values, current_values)
    outcome = resolve_submit_outcome(validation, save_outcome)
    return {
        True: lambda: validation,
        False: lambda: {
            True: lambda: outcome,
            False: lambda: {
                **outcome,
                'form_id': validation['form_id'],
                'dirty_fields': dirty_fields,
                'is_dirty': len(dirty_fields) > 0,
                'error_count': len(outcome['errors']),
            },
        }[is_fault(outcome)](),
    }[is_fault(validation)]()
