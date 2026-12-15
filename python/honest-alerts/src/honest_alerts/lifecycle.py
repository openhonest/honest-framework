from .pure import build_ack_event


# inherits: hd=python/honest-alerts/honest-alerts-lifecycle.hd::delivery_transition -> feature=python/honest-alerts/features/honest-alerts.feature::delivery_transition distinguishes transport acceptance from delivery -> test=python/honest-alerts/conformance/laws_lifecycle.py::probe_delivery_transition
# hd: delivery_transition
def delivery_transition(state, deliveries):
    match state != "created":
        case True:
            return None
    progress = set(deliveries)
    match "delivered" in progress:
        case True:
            return "deliver"
    return {True: "fail", False: None}[progress == {"terminal_failure"}]


# inherits: hd=python/honest-alerts/honest-alerts-lifecycle.hd::escalation_deadline -> feature=python/honest-alerts/features/honest-alerts.feature::escalation_deadline chooses the declared clock origin -> test=python/honest-alerts/conformance/laws_lifecycle.py::probe_escalation_deadline
# hd: escalation_deadline
def escalation_deadline(sent_at, delivered_at, ttl_seconds, origin):
    match origin:
        case "delivered":
            match delivered_at:
                case None:
                    return None
                case confirmed_at:
                    return confirmed_at + ttl_seconds
    return sent_at + ttl_seconds


# inherits: hd=python/honest-alerts/honest-alerts-lifecycle.hd::timed_transition -> feature=python/honest-alerts/features/honest-alerts.feature::timed_transition evaluates reply expiry and escalation in priority order -> test=python/honest-alerts/conformance/laws_lifecycle.py::probe_timed_transition
# hd: timed_transition
def timed_transition(at_time, expires_at, escalates_at, reply, state):
    match state:
        case "acknowledged" | "actioned" | "expired" | "failed":
            return None
    match expires_at is not None and at_time > expires_at:
        case True:
            return "expire"
    match state, reply is not None:
        case ("delivered" | "read" | "escalated"), True:
            return reply
    can_escalate = state in ("delivered", "read") and escalates_at is not None
    due = can_escalate and at_time >= escalates_at and at_time != expires_at
    return {True: "escalate", False: None}[due]


# inherits: hd=python/honest-alerts/honest-alerts-lifecycle.hd::reply_events -> feature=python/honest-alerts/features/honest-alerts.feature::reply_events publishes the declared reply intent as event data -> test=python/honest-alerts/conformance/laws_lifecycle.py::probe_reply_events
# hd: reply_events
def reply_events(message_id, actor, session, option_id, at_time, reply_payload, transition):
    facts = {
        "message_id": message_id, "actor": actor, "session": session,
        "option_id": option_id, "reply_payload": reply_payload,
    }
    replied = {"event_type": "alert.replied", "payload": {**facts, "replied_at": at_time}}
    outcome = {
        "acknowledge": {
            "event_type": "alert.acknowledged",
            "payload": build_ack_event(message_id, actor, reply_payload, session, at_time),
        },
        "action": {
            "event_type": "alert.actioned",
            "payload": {**facts, "actioned_at": at_time},
        },
    }[transition]
    return [replied, outcome]


# inherits: hd=python/honest-alerts/honest-alerts-lifecycle.hd::lifecycle_event -> feature=python/honest-alerts/features/honest-alerts.feature::lifecycle_event correlates automatic transitions with the message -> test=python/honest-alerts/conformance/laws_lifecycle.py::probe_lifecycle_event
# hd: lifecycle_event
def lifecycle_event(message_id, at_time, transition):
    event_type = {
        "fail": "alert.failed",
        "expire": "alert.expired",
        "escalate": "alert.escalated",
    }[transition]
    return {"event_type": event_type, "payload": {"message_id": message_id, "occurred_at": at_time}}
