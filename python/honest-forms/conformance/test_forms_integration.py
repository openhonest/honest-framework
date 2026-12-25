"""Live zero-mock integration proof: honest-page token extraction -> honest-forms workflow planning."""

from __future__ import annotations

from honest_page import build_manifest, extract_tokens, page_context
from honest_forms import evaluate_form_workflow


def _profile_form_spec() -> dict:
    return {
        "form_id": "account_settings",
        "fields": [
            {"name": "display_name", "kind": "text", "required": True},
            {"name": "email", "kind": "email", "required": True},
            {"name": "daily_limit", "kind": "number", "required": True},
            {"name": "role", "kind": "select", "required": True, "options": ["viewer", "editor", "admin"]},
            {"name": "alerts_enabled", "kind": "checkbox", "required": False},
            {"name": "start_date", "kind": "date", "required": False},
            {"name": "bio", "kind": "textarea", "required": False},
        ],
    }


def test_live_page_extract_tokens_to_saved_form_workflow() -> None:
    # honest-page precedence: _state > query_params > path_params
    merged = extract_tokens(
        {"role": "viewer", "display_name": "Ada"},
        {"email": "old@example.com", "daily_limit": "10"},
        {"email": "ada@example.com", "role": "editor", "daily_limit": "25"},
    )
    manifest = build_manifest(
        {"role": "viewer", "display_name": "Ada"},
        {"email": "old@example.com", "daily_limit": "10"},
        {"email": "ada@example.com", "role": "editor", "daily_limit": "25"},
    )
    assert merged == manifest

    initial = {
        "display_name": "Ada",
        "email": "old@example.com",
        "daily_limit": "10",
        "role": "viewer",
    }
    res = evaluate_form_workflow(
        {
            "spec": _profile_form_spec(),
            "initial_values": initial,
            "current_values": merged,
            "save_outcome": {"status": "saved"},
        }
    )
    ctx = page_context("Account Settings")
    assert ctx["page_title"] == "Account Settings"
    assert res["status"] == "saved"
    assert res["http_status"] == 200
    assert res["retryable"] is False
    assert res["preserve_values"] is False
    assert res["form_id"] == "account_settings"
    assert res["dirty_fields"] == ["daily_limit", "email", "role"]
    assert res["is_dirty"] is True
    assert res["error_count"] == 0


def test_live_page_extract_tokens_to_invalid_422_preserving_values() -> None:
    merged = extract_tokens(
        {"display_name": "Ada"},
        {"role": "editor"},
        {"email": "not-an-email", "daily_limit": "twelve"},
    )
    res = evaluate_form_workflow(
        {
            "spec": _profile_form_spec(),
            "initial_values": {"display_name": "Ada", "email": "ada@example.com", "daily_limit": "5", "role": "editor"},
            "current_values": merged,
            "save_outcome": {"status": "saved"},
        }
    )
    assert res["status"] == "invalid"
    assert res["http_status"] == 422
    assert res["retryable"] is False
    assert res["preserve_values"] is True
    assert res["error_count"] == 2
    assert [e["code"] for e in res["errors"]] == ["email_invalid", "number_invalid"]
    assert res["dirty_fields"] == ["daily_limit", "email"]
    assert res["is_dirty"] is True


def test_live_page_conflict_and_retryable_save_outcomes() -> None:
    merged = extract_tokens(
        {"display_name": "Ada"},
        {"email": "ada@example.com", "daily_limit": "0"},
        {"role": "admin"},
    )
    conflict = evaluate_form_workflow(
        {
            "spec": _profile_form_spec(),
            "initial_values": merged,
            "current_values": merged,
            "save_outcome": {
                "status": "conflict",
                "errors": [{"field": "email", "code": "version_mismatch", "message": "record updated elsewhere"}],
            },
        }
    )
    assert conflict["status"] == "conflict"
    assert conflict["http_status"] == 409
    assert conflict["retryable"] is False
    assert conflict["preserve_values"] is True
    assert conflict["is_dirty"] is False
    assert conflict["error_count"] == 1

    retry = evaluate_form_workflow(
        {
            "spec": _profile_form_spec(),
            "initial_values": merged,
            "current_values": merged,
            "save_outcome": {
                "status": "retryable_error",
                "errors": [{"field": "", "code": "db_timeout", "message": "temporary timeout"}],
            },
        }
    )
    assert retry["status"] == "retryable_error"
    assert retry["http_status"] == 503
    assert retry["retryable"] is True
    assert retry["preserve_values"] is True
    assert retry["error_count"] == 1
