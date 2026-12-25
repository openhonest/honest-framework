"""honest-forms — pure declarative form validation, dirty tracking, and submission outcome routing."""

from honest_forms.domain import (
    compute_dirty_fields,
    evaluate_form_workflow,
    resolve_submit_outcome,
    validate_form_spec,
    validate_submission,
)

__all__ = [
    "compute_dirty_fields",
    "evaluate_form_workflow",
    "resolve_submit_outcome",
    "validate_form_spec",
    "validate_submission",
]
