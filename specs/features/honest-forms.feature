Feature: honest-forms — pure declarative form validation, dirty tracking, and submission outcome routing

  Pure form specification validation, dirty-field tracking, submission validation,
  HTTP status outcome routing, and unified workflow planning composed alongside
  honest-page and honest-render without duplicating HTTP routing or HTML rendering.

  Scenario: _no_match_field_kind
    Given an unsupported form field kind string
    When _no_match_field_kind is called
    Then it returns a Fault with code field_kind_invalid naming validate_form_spec, the expected kinds text/email/number/select/checkbox/date/textarea, and the received kind

  Scenario: _no_match_save_status
    Given an unsupported persistence save status string
    When _no_match_save_status is called
    Then it returns a Fault with code save_status_invalid naming resolve_submit_outcome, the expected statuses saved/conflict/retryable_error/rejected, and the received status

  Scenario: _validate_one_field
    Given an accumulator state dict or Fault and a single field definition dict
    When _validate_one_field is called
    Then it propagates an incoming Fault, validates non-empty field name, checks kind against the closed field_kinds table via _no_match_field_kind, requires non-empty options for select fields, and returns a fresh state dict appending the valid field

  Scenario: validate_form_spec
    Given a form specification dict containing form_id and fields
    When validate_form_spec is called
    Then it validates non-empty form_id and non-empty fields, folds every field through _validate_one_field, propagates any Fault via is_fault, and otherwise returns a valid form spec dict

  Scenario: compute_dirty_fields
    Given initial_values and current_values dicts
    When compute_dirty_fields is called
    Then it returns the sorted list of keys across the union of both dicts whose values differ

  Scenario: _validate_field_value
    Given an accumulator dict containing submitted values and accumulated errors alongside a validated field dict
    When _validate_field_value is called
    Then it preserves numeric zero as non-empty and checks required presence, email format, numeric syntax, and select option membership without mutating the accumulator

  Scenario: validate_submission
    Given a form specification dict and a submitted values dict
    When validate_submission is called
    Then it validates the form specification via validate_form_spec, propagates any Fault via is_fault, folds _validate_field_value across all fields, and returns valid, errors, form_id, and error_count

  Scenario: resolve_submit_outcome
    Given a submission validation result dict and a persistence save outcome dict
    When resolve_submit_outcome is called
    Then it returns an invalid 422 outcome preserving values when validation failed, dispatches saved (200), conflict (409), retryable_error (503), and rejected (400) via a closed table when valid, and calls _no_match_save_status on any unknown status

  Scenario: evaluate_form_workflow
    Given a workflow request dict containing spec, initial_values, current_values, and save_outcome
    When evaluate_form_workflow is called
    Then it validates the submission via validate_submission, computes dirty fields via compute_dirty_fields, routes the outcome via resolve_submit_outcome, propagates any Fault via is_fault, and otherwise returns the unified workflow envelope
