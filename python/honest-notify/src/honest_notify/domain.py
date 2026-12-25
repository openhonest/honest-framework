from functools import reduce
from honest_type import is_fault


# inherits: hd=python/honest-notify/honest-notify.hd::_no_match_channel -> feature=specs/features/honest-notify.feature::_no_match_channel -> test=python/honest-notify/conformance/test_honest_notify.py::test_no_match_channel_unknown
# hd: _no_match_channel
def _no_match_channel(channel: str) -> dict:
    return {
        "code": "channel_invalid",
        "message": f"plan_user_notification: expected channel in dom/email/push/sms, received {channel!r}",
    }

# inherits: hd=python/honest-notify/honest-notify.hd::_no_match_category -> feature=specs/features/honest-notify.feature::_no_match_category -> test=python/honest-notify/conformance/test_honest_notify.py::test_no_match_category_unknown
# hd: _no_match_category
def _no_match_category(category: str) -> dict:
    return {
        "code": "category_invalid",
        "message": f"plan_user_notification: expected category in transactional/digest/marketing, received {category!r}",
    }

# inherits: hd=python/honest-notify/honest-notify.hd::_no_match_cadence -> feature=specs/features/honest-notify.feature::_no_match_cadence -> test=python/honest-notify/conformance/test_honest_notify.py::test_no_match_cadence_unknown
# hd: _no_match_cadence
def _no_match_cadence(cadence: str) -> dict:
    return {
        "code": "cadence_invalid",
        "message": f"project_preferences: expected cadence in immediate/daily/weekly, received {cadence!r}",
    }

# inherits: hd=python/honest-notify/honest-notify.hd::_no_match_signal -> feature=specs/features/honest-notify.feature::_no_match_signal -> test=python/honest-notify/conformance/test_honest_notify.py::test_no_match_signal_unknown
# hd: _no_match_signal
def _no_match_signal(signal: str) -> dict:
    return {
        "code": "signal_invalid",
        "message": f"normalize_provider_feedback: expected signal in hard_bounce/soft_bounce/spam_complaint/unsubscribe, received {signal!r}",
    }

# inherits: hd=python/honest-notify/honest-notify.hd::normalize_provider_feedback -> feature=specs/features/honest-notify.feature::normalize_provider_feedback -> test=python/honest-notify/conformance/test_honest_notify.py::test_normalize_provider_feedback_maps_closed_signals_and_faults
# hd: normalize_provider_feedback
def normalize_provider_feedback(feedback: dict) -> dict:
    signal = str(feedback.get("signal") or "").lower()
    channel = str(feedback.get("channel") or "")
    checks = (
        (not signal, lambda: {"code": "signal_invalid", "message": "normalize_provider_feedback: expected signal in hard_bounce/soft_bounce/spam_complaint/unsubscribe, received empty"}),
        (bool(signal not in ("hard_bounce", "soft_bounce", "spam_complaint", "unsubscribe")), lambda: _no_match_signal(signal)),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: {
            "kind": {
                "hard_bounce": "hard_bounce",
                "soft_bounce": "soft_bounce",
                "spam_complaint": "unsubscribe_all",
                "unsubscribe": "unsubscribe_all",
            }[signal],
            "channel": channel,
            "suppress_address": signal in ("hard_bounce", "spam_complaint"),
        },
    }[failed is not None]()

# inherits: hd=python/honest-notify/honest-notify.hd::_apply_pref_event -> feature=specs/features/honest-notify.feature::_apply_pref_event -> test=python/honest-notify/conformance/test_honest_notify.py::test_apply_pref_event_happy_and_fault_paths
# hd: _apply_pref_event
def _apply_pref_event(state: dict, event: dict) -> dict:
    kind = str(event.get("kind") or "")
    cadence = str(event.get("cadence") or "")
    channel = str(event.get("channel") or "")
    category = str(event.get("category") or "")
    locale = str(event.get("locale") or "")
    quiet_start_hour = int(event.get("quiet_start_hour") or 0)
    quiet_end_hour = int(event.get("quiet_end_hour") or 0)
    checks = (
        (is_fault(state), lambda: state),
        (bool(kind not in ("mute_channel", "mute_category", "set_cadence", "set_locale", "set_quiet_hours", "hard_bounce", "soft_bounce", "unsubscribe_all")), lambda: {"code": "pref_event_invalid", "message": f"_apply_pref_event: expected kind in mute_channel/mute_category/set_cadence/set_locale/set_quiet_hours/hard_bounce/soft_bounce/unsubscribe_all, received {kind!r}"}),
        (kind == "set_cadence" and bool(cadence not in ("immediate", "daily", "weekly")), lambda: _no_match_cadence(cadence)),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: {
            "mute_channel": lambda: dict(state, muted_channels=list(state.get("muted_channels") or []) + [channel]),
            "mute_category": lambda: dict(state, muted_categories=list(state.get("muted_categories") or []) + [category]),
            "set_cadence": lambda: dict(state, cadence=cadence),
            "set_locale": lambda: dict(state, locale=(locale or state.get("locale") or "en")),
            "set_quiet_hours": lambda: dict(state, quiet_start_hour=quiet_start_hour, quiet_end_hour=quiet_end_hour),
            "hard_bounce": lambda: dict(state, bounced_email=True),
            "soft_bounce": lambda: state,
            "unsubscribe_all": lambda: dict(state, unsubscribed_all=True),
        }[kind](),
    }[failed is not None]()

# inherits: hd=python/honest-notify/honest-notify.hd::project_preferences -> feature=specs/features/honest-notify.feature::project_preferences -> test=python/honest-notify/conformance/test_honest_notify.py::test_project_preferences_happy
# hd: project_preferences
def project_preferences(events: list[dict]) -> dict:
    initial = {
        "muted_channels": [],
        "muted_categories": [],
        "cadence": "immediate",
        "locale": "en",
        "quiet_start_hour": 22,
        "quiet_end_hour": 7,
        "bounced_email": False,
        "unsubscribed_all": False,
    }
    return reduce(_apply_pref_event, events, initial)

# inherits: hd=python/honest-notify/honest-notify.hd::_check_suppression -> feature=specs/features/honest-notify.feature::_check_suppression -> test=python/honest-notify/conformance/test_honest_notify.py::test_check_suppression_email_hard_bounce
# hd: _check_suppression
def _check_suppression(category: str, channel: str, prefs: dict) -> dict:
    channel_is_email = channel == 'email'
    bounced = bool(prefs.get('bounced_email'))
    cat_not_transactional = category != 'transactional'
    muted_channels = list(prefs.get('muted_channels') or [])
    muted_categories = list(prefs.get('muted_categories') or [])
    checks = (
        (channel_is_email and bounced, lambda: {'suppressed': True, 'reason': 'hard_bounced'}),
        (cat_not_transactional and bool(prefs.get('unsubscribed_all')), lambda: {'suppressed': True, 'reason': 'unsubscribed_all'}),
        (cat_not_transactional and channel in muted_channels, lambda: {'suppressed': True, 'reason': 'channel_muted'}),
        (cat_not_transactional and category in muted_categories, lambda: {'suppressed': True, 'reason': 'category_muted'}),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: {'suppressed': False, 'reason': ''},
    }[failed is not None]()

# inherits: hd=python/honest-notify/honest-notify.hd::resolve_delivery_timing -> feature=specs/features/honest-notify.feature::resolve_delivery_timing -> test=python/honest-notify/conformance/test_honest_notify.py::test_resolve_delivery_timing_digest_batching
# hd: resolve_delivery_timing
def resolve_delivery_timing(category: str, local_hour: int, prefs: dict) -> dict:
    category_is_digest = category == 'digest'
    category_not_transactional = category != 'transactional'
    cadence = str(prefs.get('cadence') or '')
    quiet_start_hour = int(prefs.get('quiet_start_hour') or 0)
    quiet_end_hour = int(prefs.get('quiet_end_hour') or 0)
    in_quiet_hours = (
        (quiet_start_hour > quiet_end_hour and (local_hour >= quiet_start_hour or local_hour < quiet_end_hour))
        or (quiet_start_hour < quiet_end_hour and (quiet_start_hour <= local_hour < quiet_end_hour))
    )
    checks = (
        (category_is_digest and bool(cadence in ('daily', 'weekly')), lambda: {'action': 'batch_for_digest', 'cadence': cadence, 'delay_seconds': 0}),
        (category_not_transactional and in_quiet_hours, lambda: {'action': 'send_via_alerts', 'cadence': 'immediate', 'delay_seconds': ((quiet_end_hour - local_hour) % 24) * 3600}),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: {'action': 'send_via_alerts', 'cadence': 'immediate', 'delay_seconds': 0},
    }[failed is not None]()

# inherits: hd=python/honest-notify/honest-notify.hd::_build_notify_plan -> feature=specs/features/honest-notify.feature::_build_notify_plan -> test=python/honest-notify/conformance/test_honest_notify.py::test_build_notify_plan_digest_batched
# hd: _build_notify_plan
def _build_notify_plan(user_id: str, template_key: str, channel: str, category: str, locale: str, local_hour: int, prefs: dict) -> dict:
    sup = _check_suppression(category, channel, prefs)
    timing = resolve_delivery_timing(category, local_hour, prefs)
    return {
        True: lambda: {
            "action": "suppress",
            "reason": sup["reason"],
            "user_id": user_id,
            "channel": channel,
            "category": category,
            "template_key": template_key,
        },
        False: lambda: {
            "action": timing["action"],
            "delay_seconds": timing["delay_seconds"],
            "cadence": timing["cadence"],
            "locale": locale,
            "alerts_handoff": {
                "recipient": {"type": "user", "id": user_id},
                "channel": channel,
                "message_type": f"notify.{category}.{template_key}",
                "delay_seconds": timing["delay_seconds"],
            },
        },
    }[sup["suppressed"]]()

# inherits: hd=python/honest-notify/honest-notify.hd::plan_user_notification -> feature=specs/features/honest-notify.feature::plan_user_notification -> test=python/honest-notify/conformance/test_honest_notify.py::test_plan_user_notification_happy
# hd: plan_user_notification
def plan_user_notification(request: dict, prefs: dict) -> dict:
    user_id = str(request.get("user_id") or "").strip()
    template_key = str(request.get("template_key") or "").strip()
    channel = str(request.get("channel") or "")
    category = str(request.get("category") or "")
    checks = (
        (not user_id, lambda: {"code": "request_invalid", "message": "plan_user_notification: expected non-empty user_id"}),
        (not template_key, lambda: {"code": "request_invalid", "message": "plan_user_notification: expected non-empty template_key"}),
        (bool(channel not in ("dom", "email", "push", "sms")), lambda: _no_match_channel(channel)),
        (bool(category not in ("transactional", "digest", "marketing")), lambda: _no_match_category(category)),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: _build_notify_plan(
            user_id=user_id,
            template_key=template_key,
            channel=channel,
            category=category,
            locale=str(request.get("locale") or prefs.get("locale") or "en").strip(),
            local_hour=int(request.get("local_hour") or 12),
            prefs=prefs,
        ),
    }[failed is not None]()

# inherits: hd=python/honest-notify/honest-notify.hd::evaluate_notify_workflow -> feature=specs/features/honest-notify.feature::evaluate_notify_workflow -> test=python/honest-notify/conformance/test_honest_notify.py::test_evaluate_notify_workflow_happy
# hd: evaluate_notify_workflow
def evaluate_notify_workflow(payload: dict) -> dict:
    events = list(payload.get("events") or [])
    request = dict(payload.get("request") or {})
    prefs = project_preferences(events)
    return {
        True: lambda: prefs,
        False: lambda: plan_user_notification(request, prefs),
    }[is_fault(prefs)]()
