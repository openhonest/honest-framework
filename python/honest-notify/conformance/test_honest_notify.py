from honest_notify.domain import _no_match_channel, _no_match_category, _no_match_cadence, _no_match_signal, normalize_provider_feedback, _apply_pref_event, project_preferences, _check_suppression, resolve_delivery_timing, _build_notify_plan, plan_user_notification, evaluate_notify_workflow


def test_no_match_channel_unknown():
    bad = '_no_match_channel("ftp")'
    res = _no_match_channel('ftp')
    assert res['code'] == 'channel_invalid'
    assert 'plan_user_notification' in res['message']
    assert 'dom/email/push/sms' in res['message']
    assert 'ftp' in res['message'].lower()

def test_no_match_channel_empty():
    bad = '_no_match_channel("")'
    res = _no_match_channel('')
    assert res['code'] == 'channel_invalid'
    assert 'plan_user_notification' in res['message']
    assert 'dom/email/push/sms' in res['message']
    assert '' in res['message'].lower()

def test_no_match_category_unknown():
    res = _no_match_category('invalid-category')
    assert res['code'] == 'category_invalid'
    assert 'message' in res and bool(res['message'])
    assert 'invalid-category' in res['message']

def test_no_match_cadence_unknown():
    bad = '_no_match_cadence("fortnightly")'
    res = _no_match_cadence("fortnightly")
    assert res['code'] == 'cadence_invalid'
    assert 'project_preferences' in res['message']
    assert 'fortnightly' in res['message']

def test_no_match_cadence_empty():
    res = _no_match_cadence("")
    assert res['code'] == 'cadence_invalid'
    assert 'project_preferences' in res['message']
    assert '' in res['message']

def test_no_match_signal_unknown():
    bad = '_unknown_signal'
    res = _no_match_signal(bad)
    assert res['code'] == 'signal_invalid'
    assert 'normalize_provider_feedback' in res['message']
    assert bad in res['message']

def test_no_match_signal_closed_vocab():
    ok = 'hard_bounce'
    res = _no_match_signal(ok)
    assert res['code'] == 'signal_invalid'
    assert 'normalize_provider_feedback' in res['message']
    assert ok in res['message']

def test_normalize_provider_feedback_maps_closed_signals_and_faults():
    ok = normalize_provider_feedback({"signal": "hard_bounce", "channel": 'email'})
    assert ok["kind"] == 'hard_bounce'
    bad = normalize_provider_feedback({"signal": "mystery", "channel": 'email'})
    assert bad["code"] == "signal_invalid"
    assert "mystery" in bad["message"].lower()

def test_apply_pref_event_happy_and_fault_paths():
    initial = {
        'muted_channels': ['email'],
        'muted_categories': ['marketing'],
        'cadence': 'immediate',
        'locale': 'en',
        'quiet_start_hour': 22,
        'quiet_end_hour': 7,
        'bounced_email': True,
        'unsubscribed_all': False,
    }
    assert _apply_pref_event(initial, {'kind': 'mute_channel', 'channel': 'sms'})['muted_channels'] == ['email', 'sms']
    assert _apply_pref_event(initial, {'kind': 'mute_category', 'category': 'transactional'})['muted_categories'] == ['marketing', 'transactional']
    assert _apply_pref_event(initial, {'kind': 'set_cadence', 'cadence': 'daily'})['cadence'] == 'daily'
    assert _apply_pref_event(initial, {'kind': 'set_locale', 'locale': 'fr'})['locale'] == 'fr'
    assert _apply_pref_event(initial, {'kind': 'set_quiet_hours', 'quiet_start_hour': 1, 'quiet_end_hour': 5}) == {'muted_channels': ['email'], 'muted_categories': ['marketing'], 'cadence': 'immediate', 'locale': 'en', 'quiet_start_hour': 1, 'quiet_end_hour': 5, 'bounced_email': True, 'unsubscribed_all': False}
    assert _apply_pref_event(initial, {'kind': 'hard_bounce', 'channel': 'email'})['bounced_email'] is True
    assert _apply_pref_event(initial, {'kind': 'soft_bounce', 'channel': 'email'})['bounced_email'] is True
    assert _apply_pref_event(initial, {'kind': 'unsubscribe_all', 'channel': 'email'})['unsubscribed_all'] is True
    bad = _apply_pref_event(initial, {'kind': 'unknown_kind'})
    assert bad['code'] == 'pref_event_invalid'
    assert 'unknown_kind' in bad['message'].lower()

def test_project_preferences_happy():
    events = [
        {'kind': 'mute_channel', 'channel': 'email'},
        {'kind': 'set_cadence', 'cadence': 'daily'},
        {'kind': 'hard_bounce', 'channel': 'email'},
        {'kind': 'unsubscribe_all', 'channel': 'sms'},
    ]
    res = project_preferences(events)
    assert res['muted_channels'] == ['email']
    assert res['cadence'] == 'daily'
    assert res['bounced_email'] is True
    assert res['unsubscribed_all'] is True

def test_project_preferences_fault():
    bad_event = {'kind': 'pref_event_invalid', 'unknown_field': 9}
    res = project_preferences([bad_event])
    assert res['code'] == 'pref_event_invalid'
    assert 'pref_event_invalid' in res['message'].lower()

def test_check_suppression_email_hard_bounce():
    res = _check_suppression('transactional', 'email', {'bounced_email': True})
    assert res['suppressed'] is True
    assert res['reason'] == 'hard_bounced'

def test_check_suppression_unsubscribed_all_marketing():
    res = _check_suppression('marketing', 'push', {'unsubscribed_all': True})
    assert res['suppressed'] is True
    assert res['reason'] == 'unsubscribed_all'

def test_check_suppression_allowed_transactional():
    res = _check_suppression('transactional', 'sms', {'muted_channels': ['sms'], 'muted_categories': ['marketing']})
    assert res['suppressed'] is False
    assert res['reason'] == ''

def test_resolve_delivery_timing_digest_batching():
    res = resolve_delivery_timing('digest', 14, {'cadence': 'daily'})
    assert res['action'] == 'batch_for_digest'
    assert res['cadence'] == 'daily'
    assert res['delay_seconds'] == 0

def test_resolve_delivery_timing_non_transactional_quiet_hours():
    res = resolve_delivery_timing('marketing', 23, {'quiet_start_hour': 22, 'quiet_end_hour': 7})
    assert res['action'] == 'send_via_alerts'
    assert res['cadence'] == 'immediate'
    assert res['delay_seconds'] == 28800

def test_resolve_delivery_timing_transactional_allowed_during_quiet():
    res = resolve_delivery_timing('transactional', 2, {'quiet_start_hour': 22, 'quiet_end_hour': 7})
    assert res['action'] == 'send_via_alerts'
    assert res['cadence'] == 'immediate'
    assert res['delay_seconds'] == 0

def test_build_notify_plan_digest_batched():
    res = _build_notify_plan(
        user_id="u-1",
        template_key="welcome",
        channel="email",
        category="digest",
        locale="fr",
        local_hour=23,
        prefs={'muted_channels': [], 'cadence': 'weekly', 'bounced_email': False, 'unsubscribed_all': False},
    )
    assert res['action'] == 'batch_for_digest'
    assert res['cadence'] == 'weekly'
    assert res['delay_seconds'] == 0
    assert res['locale'] == 'fr'
    assert res['alerts_handoff']['message_type'] == 'notify.digest.welcome'

def test_build_notify_plan_email_suppressed_after_hard_bounce():
    res = _build_notify_plan(
        user_id="u-2",
        template_key="receipt",
        channel="email",
        category="transactional",
        locale="de",
        local_hour=14,
        prefs={'muted_channels': [], 'cadence': 'immediate', 'bounced_email': True, 'unsubscribed_all': False},
    )
    assert res['action'] == 'suppress'
    assert res['reason'] == 'hard_bounced'
    assert res['user_id'] == "u-2"
    assert res['channel'] == "email"
    assert res['category'] == "transactional"
    assert res['template_key'] == "receipt"

def test_build_notify_plan_sms_during_quiet_hours():
    res = _build_notify_plan(
        user_id="u-3",
        template_key="reminder",
        channel="sms",
        category="marketing",
        locale="es",
        local_hour=2,
        prefs={'muted_channels': [], 'cadence': 'immediate', 'bounced_email': False, 'unsubscribed_all': False, 'quiet_start_hour': 22, 'quiet_end_hour': 7},
    )
    assert res['action'] == 'send_via_alerts'
    assert res['cadence'] == 'immediate'
    assert res['delay_seconds'] == 18000
    assert res['locale'] == 'es'
    assert res['alerts_handoff']['message_type'] == 'notify.marketing.reminder'

def test_plan_user_notification_happy():
    req = {'user_id': 'u-1', 'template_key': 'welcome', 'channel': 'email', 'category': 'transactional', 'locale': 'fr', 'local_hour': 23}
    prefs = {'muted_channels': ['sms'], 'muted_categories': ['marketing'], 'cadence': 'daily', 'locale': 'en', 'quiet_start_hour': 22, 'quiet_end_hour': 7, 'bounced_email': True, 'unsubscribed_all': False}
    res = plan_user_notification(req, prefs)
    assert res['action'] == 'suppress'
    assert res['reason'] == 'hard_bounced'
    assert res['user_id'] == 'u-1'
    assert res['channel'] == 'email'
    assert res['category'] == 'transactional'
    assert res['template_key'] == 'welcome'

def test_plan_user_notification_fault():
    bad_req = {'user_id': '', 'template_key': 'welcome', 'channel': 'email', 'category': 'transactional'}
    bad_chan = {'user_id': 'u-1', 'template_key': 'welcome', 'channel': 'mystery', 'category': 'transactional'}
    bad_cat = {'user_id': 'u-1', 'template_key': 'welcome', 'channel': 'email', 'category': 'rogue'}
    res_req = plan_user_notification(bad_req, {})
    res_chan = plan_user_notification(bad_chan, {})
    res_cat = plan_user_notification(bad_cat, {})
    assert res_req['code'] == 'request_invalid'
    assert 'user_id' in res_req['message'].lower()
    assert res_chan['code'] == 'channel_invalid'
    assert 'mystery' in res_chan['message'].lower()
    assert res_cat['code'] == 'category_invalid'
    assert 'rogue' in res_cat['message'].lower()

def test_evaluate_notify_workflow_happy():
    payload = {
        'events': [{'kind': 'mute_channel', 'channel': 'email'}],
        'request': {'user_id': "u-1", 'template_key': 'welcome', 'channel': 'email', 'category': 'transactional', 'locale': 'fr', 'local_hour': 23},
    }
    res = evaluate_notify_workflow(payload)
    assert res['action'] == 'send_via_alerts'
    assert res['alerts_handoff']['message_type'] == 'notify.transactional.welcome'

def test_evaluate_notify_workflow_fault():
    bad = evaluate_notify_workflow({'events': [{'kind': 'unknown'}], 'request': {'user_id': "", 'template_key': 'welcome', 'channel': 'email', 'category': 'transactional'}})
    assert bad['code'] == 'pref_event_invalid'
    assert 'unknown' in bad['message'].lower()

def test_project_preferences_mut_1_initial_values():
    result = project_preferences([])
    assert result == {
        "muted_channels": [],
        "muted_categories": [],
        "cadence": "immediate",
        "locale": "en",
        "quiet_start_hour": 22,
        "quiet_end_hour": 7,
        "bounced_email": False,
        "unsubscribed_all": False,
    }

def test_project_preferences_mut_1_quiet_start_hour():
    result = project_preferences([])
    assert result["quiet_start_hour"] == 22

def test_project_preferences_mut_1_quiet_end_hour():
    result = project_preferences([])
    assert result["quiet_end_hour"] == 7

def test_project_preferences_mut_1_unsubscribed_all():
    result = project_preferences([])
    assert result["unsubscribed_all"] == False

def test_project_preferences_mut_1_keys():
    result = project_preferences([])
    assert set(result.keys()) == {
        "muted_channels",
        "muted_categories",
        "cadence",
        "locale",
        "quiet_start_hour",
        "quiet_end_hour",
        "bounced_email",
        "unsubscribed_all",
    }

def test_normalize_provider_feedback_mut_0_empty_and_fault():
    assert normalize_provider_feedback({"signal": "", "channel": "sms"})["code"] == "signal_invalid"

def test_normalize_provider_feedback_mut_0_boundaries_and_enum():
    ok = normalize_provider_feedback({"signal": "hard_bounce", "channel": "email"})
    assert ok["kind"] == "hard_bounce"
    assert ok["channel"] == "email"
    assert ok["suppress_address"] is True

def test_normalize_provider_feedback_mut_0_empty_and_faults():
    assert normalize_provider_feedback({"signal": "", "channel": "sms"})["code"] == "signal_invalid"
    assert normalize_provider_feedback({"signal": "mystery", "channel": "sms"})["code"] == "signal_invalid"

def test_normalize_provider_feedback_mut_0_all_kinds_and_suppress():
    assert normalize_provider_feedback({"signal": "hard_bounce", "channel": "email"})["kind"] == "hard_bounce"
    assert normalize_provider_feedback({"signal": "soft_bounce", "channel": "sms"})["kind"] == "soft_bounce"
    assert normalize_provider_feedback({"signal": "spam_complaint", "channel": "web"})["kind"] == "unsubscribe_all"
    assert normalize_provider_feedback({"signal": "unsubscribe", "channel": "call"})["kind"] == "unsubscribe_all"
    assert normalize_provider_feedback({"signal": "hard_bounce", "channel": "email"})["suppress_address"] is True
    assert normalize_provider_feedback({"signal": "spam_complaint", "channel": "web"})["suppress_address"] is True
    assert normalize_provider_feedback({"signal": "soft_bounce", "channel": "sms"})["suppress_address"] is False
    assert normalize_provider_feedback({"signal": "unsubscribe", "channel": "call"})["suppress_address"] is False

def test_normalize_provider_feedback_mut_1_empty_signal():
    feedback = {}
    result = normalize_provider_feedback(feedback)
    assert result["code"] == "signal_invalid"
    assert result["message"] == "normalize_provider_feedback: expected signal in hard_bounce/soft_bounce/spam_complaint/unsubscribe, received empty"

def test_plan_user_notification_mut_0_faults():
    assert plan_user_notification({"user_id": "", "template_key": "t-1"}, {}) == {"code": "request_invalid", "message": "plan_user_notification: expected non-empty user_id"}
    assert plan_user_notification({"user_id": "u-1", "template_key": ""}, {}) == {"code": "request_invalid", "message": "plan_user_notification: expected non-empty template_key"}
    assert plan_user_notification({"user_id": "u-1", "template_key": "t-1", "channel": "mystery"}, {})["code"] == "channel_invalid"
    assert plan_user_notification({"user_id": "u-1", "template_key": "t-1", "channel": "dom", "category": "rogue"}, {})["code"] == "category_invalid"

def test_build_notify_plan_mut_0_alerts_handoff_fields():
    row = _build_notify_plan("u-1", "t-2", 'sms', "welcome", "fr-FR", 13, {'sms': {'window': {"start": 9, "end": 17}}})
    assert row["alerts_handoff"] == {
        "recipient": {"type": "user", "id": "u-1"},
        "channel": 'sms',
        "message_type": "notify.welcome.t-2",
        "delay_seconds": 0,
    }

def test_check_suppression_mut_0_muted_channels():
    assert _check_suppression('bulk', 'email', {'muted_channels': ['email']}) == {'suppressed': True, 'reason': 'channel_muted'}
    assert _check_suppression('bulk', 'sms', {'muted_channels': ['email']}) == {'suppressed': False, 'reason': ''}
    assert _check_suppression('transactional', 'email', {'muted_channels': ['email']}) == {'suppressed': False, 'reason': ''}

def test_check_suppression_mut_1_category_muted():
    assert _check_suppression('promotional', 'email', {'bounced_email': False, 'muted_categories': ['promotional']}) == {'suppressed': True, 'reason': 'category_muted'}

def test_check_suppression_mut_2_muted_categories_empty():
    assert _check_suppression('promotional', 'email', {'bounced_email': False, 'muted_categories': []}) == {'suppressed': False, 'reason': ''}

def test_check_suppression_mut_3_suppressed_key():
    assert _check_suppression('promotional', 'email', {'bounced_email': False, 'muted_categories': ['promotional']})['suppressed'] == True

def test_check_suppression_mut_4_reason_key():
    assert _check_suppression('promotional', 'email', {'bounced_email': False, 'muted_categories': ['promotional']})['reason'] == 'category_muted'

def test_check_suppression_mut_5_empty_reason():
    assert _check_suppression('transactional', 'email', {'bounced_email': False, 'muted_categories': []})['reason'] == ''

def test_check_suppression_mut_6_false_reason():
    assert _check_suppression('transactional', 'email', {'bounced_email': False, 'muted_categories': []}) == {'suppressed': False, 'reason': ''}

def test_resolve_delivery_timing_mut_0_digest_with_all_cadences_and_boundaries():
    assert resolve_delivery_timing('digest', 0, {'cadence': 'daily'})['action'] == 'batch_for_digest'
    assert resolve_delivery_timing('digest', 0, {'cadence': 'weekly'})['action'] == 'batch_for_digest'
    assert resolve_delivery_timing('digest', 0, {'cadence': 'invalid'})['action'] == 'send_via_alerts'
    assert resolve_delivery_timing('transactional', 0, {'cadence': 'daily'})['action'] == 'send_via_alerts'

def test_resolve_delivery_timing_mut_0_digest_with_invalid_cadence():
    assert resolve_delivery_timing('digest', 15, {'cadence': 'monthly'}) == {'action': 'send_via_alerts', 'cadence': 'immediate', 'delay_seconds': 0}

def test_resolve_delivery_timing_mut_0_transactional_during_quiet():
    assert resolve_delivery_timing('transactional', 3, {'quiet_start_hour': 2, 'quiet_end_hour': 4}) == {'action': 'send_via_alerts', 'cadence': 'immediate', 'delay_seconds': 0}

def test_resolve_delivery_timing_mut_0_all_prefs_empty():
    assert resolve_delivery_timing('adhoc', 11, {}) == {'action': 'send_via_alerts', 'cadence': 'immediate', 'delay_seconds': 0}

def test_resolve_delivery_timing_mut_0_quiet_window_exclusive_bounds():
    assert resolve_delivery_timing('bulk', 12, {'cadence': 'immediate', 'quiet_start_hour': 12, 'quiet_end_hour': 14}) == {'action': 'send_via_alerts', 'cadence': 'immediate', 'delay_seconds': 7200}

def test_apply_pref_event_mut_0_quiet_hours():
    before = {"muted_channels": ['email'], "muted_categories": ['refund'], "cadence": "daily", "locale": "fr", "quiet_start_hour": 0, "quiet_end_hour": 0, "bounced_email": False, "unsubscribed_all": False}
    assert _apply_pref_event(before, {"kind": "set_quiet_hours", "cadence": "", "channel": "email", "category": "refund", "locale": "", "quiet_start_hour": 1, "quiet_end_hour": 2})["quiet_start_hour"] == 1
    assert _apply_pref_event(before, {"kind": "set_quiet_hours", "cadence": "", "channel": "email", "category": "refund", "locale": "", "quiet_start_hour": 0, "quiet_end_hour": (-1)})["quiet_end_hour"] == (-1)

def test_apply_pref_event_mut_0_set_locale():
    before = {"muted_channels": ['email'], "muted_categories": ['refund'], "cadence": "daily", "locale": "fr", "quiet_start_hour": 0, "quiet_end_hour": 0, "bounced_email": False, "unsubscribed_all": False}
    assert _apply_pref_event(before, {"kind": "set_locale", "cadence": "", "channel": "email", "category": "refund", "locale": "de", "quiet_start_hour": 0, "quiet_end_hour": 0})["locale"] == "de"
    assert _apply_pref_event(before, {"kind": "set_locale", "cadence": "", "channel": "email", "category": "refund", "locale": "", "quiet_start_hour": 0, "quiet_end_hour": 0})["locale"] == "fr"

def test_apply_pref_event_mut_0_quiet_hours():
    before = {"muted_channels": [], "muted_categories": [], "cadence": "immediate", "locale": "en", "bounced_email": False, "unsubscribed_all": False}
    assert _apply_pref_event(before, {"kind": "set_quiet_hours", "quiet_start_hour": 9, "quiet_end_hour": 17})["quiet_start_hour"] == 9
    assert _apply_pref_event(before, {"kind": "set_quiet_hours", "quiet_start_hour": 0, "quiet_end_hour": 23})["quiet_start_hour"] == 0
    assert _apply_pref_event(before, {"kind": "set_quiet_hours", "quiet_start_hour": 23, "quiet_end_hour": 0})["quiet_start_hour"] == 23

def test_apply_pref_event_mut_0_set_locale():
    before = {"muted_channels": [], "muted_categories": [], "cadence": "immediate", "locale": "en", "bounced_email": False, "unsubscribed_all": False}
    assert _apply_pref_event(before, {"kind": "set_locale", "locale": "fr"})["locale"] == "fr"
    assert _apply_pref_event(before, {"kind": "set_locale", "locale": ""})["locale"] == "en"
    assert _apply_pref_event({"locale": "de"}, {"kind": "set_locale", "locale": ""})["locale"] == "de"

def test_apply_pref_event_mut_1_kind_empty():
    state = {}
    event = {"kind": "", "cadence": "immediate"}
    result = _apply_pref_event(state, event)
    assert result == {"code": "pref_event_invalid", "message": "_apply_pref_event: expected kind in mute_channel/mute_category/set_cadence/set_locale/set_quiet_hours/hard_bounce/soft_bounce/unsubscribe_all, received ''"}

def test_apply_pref_event_mut_1_cadence_immediate_empty():
    state = {}
    event = {"kind": "set_cadence", "cadence": "immediate"}
    result = _apply_pref_event(state, event)
    assert result == {"cadence": "immediate"}

def test_apply_pref_event_mut_1_cadence_weekly_empty():
    state = {}
    event = {"kind": "set_cadence", "cadence": "weekly"}
    result = _apply_pref_event(state, event)
    assert result == {"cadence": "weekly"}

def test_apply_pref_event_mut_1_locale_empty():
    state = {}
    event = {"kind": "set_locale", "locale": ""}
    result = _apply_pref_event(state, event)
    assert result == {"locale": "en"}

def test_apply_pref_event_close_0_quiet_end_default():
    res = _apply_pref_event({'quiet_start_hour': 22, 'quiet_end_hour': 7}, {'kind': 'set_quiet_hours', 'quiet_start_hour': 22})
    assert res['quiet_end_hour'] == 0

def test_apply_pref_event_close_0_bad_cadence():
    res = _apply_pref_event({}, {'kind': 'set_cadence', 'cadence': 'hourly'})
    assert res['code'] == 'cadence_invalid'

def test_apply_pref_event_close_0_mute_channel_valid():
    res = _apply_pref_event({}, {'kind': 'mute_channel', 'channel': 'sms'})
    assert 'code' not in res

def test_plan_user_notification_close_0_local_hour_and_quiet_hours():
    assert plan_user_notification({"user_id": "u", "template_key": "t", "channel": "email", "category": 'marketing'}, {'quiet_start_hour': 12, 'quiet_end_hour': 13})["delay_seconds"] == 3600
    assert plan_user_notification({"user_id": "u", "template_key": "t", "channel": "email", "category": 'marketing'}, {'quiet_start_hour': 13, 'quiet_end_hour': 14})["delay_seconds"] == 0
    assert plan_user_notification({"user_id": "u", "template_key": "t", "channel": "email", "category": 'marketing', "local_hour": 10}, {'quiet_start_hour': 9, 'quiet_end_hour': 11})["delay_seconds"] == 3600

def test_plan_user_notification_close_0_channels():
    assert plan_user_notification({"user_id": "u", "template_key": "t", "channel": "push", "category": "transactional"}, {})["alerts_handoff"]["channel"] == "push"
    assert plan_user_notification({"user_id": "u", "template_key": "t", "channel": "sms", "category": "transactional"}, {})["alerts_handoff"]["channel"] == "sms"

def test_plan_user_notification_close_0_categories():
    res = plan_user_notification({"user_id": "u", "template_key": "t", "channel": "email", "category": "digest"}, {})
    assert res["alerts_handoff"]["message_type"].startswith("notify.digest.")
    res = plan_user_notification({"user_id": "u", "template_key": "t", "channel": "email", "category": "marketing"}, {})
    assert res["alerts_handoff"]["message_type"].startswith("notify.marketing.")

def test_plan_user_notification_close_0_locale_fallbacks():
    assert plan_user_notification({"user_id": "u", "template_key": "t", "channel": "email", "category": "transactional", "locale": "es"}, {'locale': 'fr'})["locale"] == "es"
    assert plan_user_notification({"user_id": "u", "template_key": "t", "channel": "email", "category": "transactional"}, {'locale': 'fr'})["locale"] == "fr"
    assert plan_user_notification({"user_id": "u", "template_key": "t", "channel": "email", "category": "transactional"}, {})["locale"] == "en"

def test_plan_user_notification_close_0_local_hour_quiet_window():
    assert plan_user_notification({"user_id": "u", "template_key": "t", "channel": "email", "category": "marketing"}, {'quiet_start_hour': 12, 'quiet_end_hour': 13})["delay_seconds"] == 3600
    assert plan_user_notification({"user_id": "u", "template_key": "t", "channel": "email", "category": "marketing"}, {'quiet_start_hour': 13, 'quiet_end_hour': 14})["delay_seconds"] == 0
    assert plan_user_notification({"user_id": "u", "template_key": "t", "channel": "email", "category": "marketing", "local_hour": 10}, {'quiet_start_hour': 9, 'quiet_end_hour': 11})["delay_seconds"] == 3600

def test_resolve_delivery_timing_close_0_overnight_quiet():
    assert resolve_delivery_timing('marketing', 22, {'quiet_start_hour': 22, 'quiet_end_hour': 7})['delay_seconds'] == 32400
    assert resolve_delivery_timing('marketing', 7, {'quiet_start_hour': 22, 'quiet_end_hour': 7})['delay_seconds'] == 0

def test_resolve_delivery_timing_close_0_daytime_quiet():
    assert resolve_delivery_timing('marketing', 10, {'quiet_start_hour': 9, 'quiet_end_hour': 17})['delay_seconds'] == 25200
    assert resolve_delivery_timing('marketing', 17, {'quiet_start_hour': 9, 'quiet_end_hour': 17})['delay_seconds'] == 0
    assert resolve_delivery_timing('marketing', 20, {'quiet_start_hour': 9, 'quiet_end_hour': 17})['delay_seconds'] == 0

def test_resolve_delivery_timing_close_0_equal_quiet_hours():
    assert resolve_delivery_timing('marketing', 10, {'quiet_start_hour': 10, 'quiet_end_hour': 10})['delay_seconds'] == 0

def test_resolve_delivery_timing_close_0_missing_quiet_start():
    assert resolve_delivery_timing('marketing', -1, {'quiet_end_hour': 6})['delay_seconds'] == 0

def test_resolve_delivery_timing_close_0_missing_quiet_end():
    assert resolve_delivery_timing('marketing', 0, {'quiet_start_hour': 22})['delay_seconds'] == 0
