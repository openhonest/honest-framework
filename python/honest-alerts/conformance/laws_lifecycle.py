from honest_alerts.lifecycle import delivery_transition, escalation_deadline, lifecycle_event, reply_events, timed_transition


def probe_delivery_transition():
    cases = [
        ([], None),
        (["delivered"], "deliver"),
        (["terminal_failure"], "fail"),
        (["terminal_failure", "terminal_failure"], "fail"),
        (["pending"], None),
        (["accepted"], None),
        (["retryable_failure"], None),
        (["terminal_failure", "pending"], None),
        (["terminal_failure", "accepted"], None),
        (["terminal_failure", "retryable_failure"], None),
        (["terminal_failure", "accepted", "delivered", "retryable_failure"], "deliver"),
    ]
    for deliveries, expected in cases:
        assert delivery_transition("created", deliveries) == expected
    for state in ("delivered", "read", "escalated", "acknowledged", "actioned", "expired", "failed"):
        assert delivery_transition(state, ["delivered"]) is None
        assert delivery_transition(state, ["terminal_failure"]) is None


def probe_escalation_deadline():
    cases = [
        ((11, 32, 20, None), 31),
        ((11, 32, 20, "sent"), 31),
        ((11, None, 20, "sent"), 31),
        ((11, 32, 20, "delivered"), 52),
        ((11, None, 20, "delivered"), None),
        ((-8, 0, 20, "delivered"), 20),
    ]
    for args, expected in cases:
        assert escalation_deadline(*args) == expected


def probe_timed_transition():
    cases = [
        ((98, 100, 99, None, "delivered"), None),
        ((99, 100, 99, None, "delivered"), "escalate"),
        ((98, 100, 97, None, "read"), "escalate"),
        ((100, 100, 100, None, "read"), None),
        ((100, 100, 90, None, "read"), None),
        ((101, 100, 100, None, "read"), "expire"),
        ((100, 100, 100, "acknowledge", "read"), "acknowledge"),
        ((100, 100, 100, "action", "escalated"), "action"),
        ((101, 100, 100, "acknowledge", "delivered"), "expire"),
        ((99, 100, 98, "action", "delivered"), "action"),
        ((100, None, 100, None, "read"), "escalate"),
        ((100, None, None, None, "read"), None),
        ((100, None, 100, None, "created"), None),
        ((100, None, 100, None, "escalated"), None),
        ((100, None, None, "acknowledge", "created"), None),
        ((100, None, None, "acknowledge", "delivered"), "acknowledge"),
        ((100, None, None, "action", "read"), "action"),
        ((100, None, None, "action", "escalated"), "action"),
        ((100, 99, None, None, "created"), "expire"),
        ((100, 99, None, None, "delivered"), "expire"),
        ((100, 99, None, None, "escalated"), "expire"),
    ]
    for state in ("acknowledged", "actioned", "expired", "failed"):
        cases.append(((100, 99, 99, "action", state), None))
        cases.append(((100, None, 99, "acknowledge", state), None))
        cases.append(((100, None, 99, None, state), None))
    for args, expected in cases:
        assert timed_transition(*args) == expected, args


def probe_reply_events():
    actor = {"type": "user", "id": "recipient", "tenant_id": "tenant"}
    for mode, option_id, session in (("acknowledge", "reject", "session"), ("action", "approve", None)):
        reply_payload = {"context": "answer"}
        facts = {"message_id": "message", "actor": actor, "session": session, "reply_payload": reply_payload}
        observation = {**facts, "option_id": option_id, "replied_at": 999}
        expected = {
            "acknowledge": {"event_type": "alert.acknowledged", "payload": {**facts, "acknowledged_at": 999}},
            "action": {"event_type": "alert.actioned", "payload": {**facts, "option_id": option_id, "actioned_at": 999}},
        }[mode]
        assert reply_events("message", actor, session, option_id, 999, reply_payload, mode) == [
            {"event_type": "alert.replied", "payload": observation}, expected,
        ]



def probe_lifecycle_event():
    for transition, event_type in (
        ("fail", "alert.failed"), ("expire", "alert.expired"), ("escalate", "alert.escalated"),
    ):
        assert lifecycle_event("message", 71, transition) == {
            "event_type": event_type, "payload": {"message_id": "message", "occurred_at": 71},
        }
