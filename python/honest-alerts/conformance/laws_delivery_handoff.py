"""Conformance for the committed queue handoff using real Dispatch and inert adapters."""
from honest_alerts.delivery import build_packets, deliver_pending, delivery_event, handoff_plan, run_handoff
from honest_dispatch import empty_registry, register_channel


def row(delivery_id, **changes):
    return {
        "delivery_id": delivery_id, "message_id": "message", "channel": "inert",
        "recipient": {"type": "actor", "id": "resolved"}, "deliver_at": 100,
        "route_id": "route", "status": "pending", **changes,
    }


def message(**changes):
    return {"message_id": "message", "payload": {"text": "alert"}, **changes}


def packet(item, metadata):
    return {
        "delivery_id": item["delivery_id"], "message_id": "message",
        "channel": item["channel"], "recipient": item["recipient"],
        "payload": {"text": "alert"}, "metadata": {**metadata, "route_id": item["route_id"]},
    }


def receipt(item, status):
    return {
        "delivery_id": item["delivery_id"], "message_id": item["message_id"],
        "channel": item["channel"], "status": status,
        "delivered_at": "2026-12-12T10:00:00Z", "external_ref": "inert-1",
    }


def registry(seen):
    def send(item):
        seen.append(item)
        return receipt(item, {"z": "delivered", "a": "accepted"}[item["delivery_id"]])

    return register_channel(empty_registry(), {
        "channel": "inert",
        "recipient_recognizer": {"kind": "predicate", "fn": lambda target: target["id"] == "resolved"},
        "payload_contract": lambda payload: payload == {"text": "alert"},
        "send": send,
        "test_fixture_generator": lambda name, context: None,
    })


def probe_build_packets():
    metadata = {"trace": "caller", "route_id": "overridden"}
    queued = [
        row("z", route_id="z-route"), row("future", deliver_at=101, message_id="missing"),
        row("closed", status="delivered", message_id="missing"), row("a", deliver_at=98),
    ]
    result = build_packets(queued, {"message": message()}, 100, metadata)
    assert result == [packet(queued[0], metadata), packet(queued[3], metadata)]
    assert metadata == {"trace": "caller", "route_id": "overridden"}
    assert result[0]["metadata"] is not result[1]["metadata"]
    assert build_packets(queued, {}, 97, metadata) == []


def probe_run_handoff():
    channels_seen = []
    for messages, found in (({"message": message()}, None),
                            ({"message": message(), "absent": message()}, "message")):
        result = run_handoff([row("z"), row("bad", message_id="absent")],
                             messages, 100, registry(channels_seen), {})
        assert result == {
            "is_err": True, "category": "server", "code": "delivery_message_unavailable",
            "message": "Load the matching alert.sent Message before handing off this delivery.",
            "detail": {"delivery_id": "bad", "message_id": "absent", "found_message_id": found},
            "results": [],
        }
        assert channels_seen == []


def probe_handoff_plan():
    seen = []
    packets = [packet(row("z"), {}), packet(row("missing", channel="unknown"), {}), packet(row("a"), {})]
    result = handoff_plan(registry(seen), packets)
    assert seen == [packets[0], packets[2]]
    assert result["outcomes"][0] == receipt(packets[0], "delivered")
    assert result["outcomes"][1]["dispatch_category"] == "unknown_channel"
    assert result["outcomes"][2] == receipt(packets[2], "accepted")


def probe_delivery_event():
    item = packet(row("z", route_id="override"), {})
    identity = {
        "delivery_id": "z", "message_id": "message", "channel": "inert", "route_id": "override",
    }
    for status in ("accepted", "delivered"):
        outcome = receipt(item, status)
        assert delivery_event(item, outcome) == {
            "event_type": "alert.delivered",
            "payload": {**identity, "status": status, "delivered_at": outcome["delivered_at"],
                        "external_ref": "inert-1", "cause": None},
        }
    fault = {
        "is_err": True, "code": "timeout", "category": "server", "message": "timed out",
        "results": [], "dispatch_category": "timeout", "retryable": True,
        "detail": {"channel": "inert", "delivery_id": "z"},
    }
    assert delivery_event(item, fault) == {
        "event_type": "alert.delivery_failed",
        "payload": {**identity, "status": "failed", "delivered_at": None, "external_ref": None,
                    "cause": fault},
    }


def probe_deliver_pending():
    seen = []
    channels = registry(seen)
    queued = [row("z"), row("unknown", channel="unregistered"), row("a", deliver_at=99)]
    messages = {"message": message()}
    metadata = {"trace": "batch"}
    result = deliver_pending(queued, messages, 100, channels, metadata)
    assert seen == [packet(queued[0], metadata), packet(queued[2], metadata)]
    assert [item["event_type"] for item in result] == [
        "alert.delivered", "alert.delivery_failed", "alert.delivered",
    ]
    assert [item["payload"]["delivery_id"] for item in result] == ["z", "unknown", "a"]
    assert [item["payload"]["status"] for item in result] == ["delivered", "failed", "accepted"]
    assert result[1]["payload"]["cause"]["detail"]["delivery_id"] == "unknown"
    assert deliver_pending(queued, messages, 98, channels, metadata) == []
    assert len(seen) == 2
