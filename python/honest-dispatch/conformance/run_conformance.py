"""Exercise the public dispatch contract with inert adapters."""
from collections import Counter
from itertools import product

import honest_dispatch
from honest_dispatch.registry import adapter_is_valid
from honest_dispatch import (
    deliver, deliver_plan, dispatch_honesty, empty_registry, register_channel,
    registered_channel, registered_channels,
)


def packet(**changes):
    return {
        "delivery_id": "delivery-1", "message_id": "message-3", "channel": "inert",
        "recipient": "target", "payload": {"text": "data"}, "metadata": {},
        **changes,
    }


def receipt(item):
    return {
        **{key: item[key] for key in ("delivery_id", "message_id", "channel")},
        "status": "accepted", "delivered_at": "2026-12-12T00:00:00Z", "external_ref": None,
    }


def transport_fault(item, kind):
    return {
        "is_err": True, "code": kind, "message": kind,
        "category": "client" if kind in {"rejected", "invalid_recipient", "invalid_payload"} else "server", "results": [],
        "detail": {"channel": item["channel"], "delivery_id": item["delivery_id"]},
        "dispatch_category": kind, "retryable": kind in {"unreachable", "timeout", "rate_limited"},
    }


def fixture(kind, context):
    return {
        "valid": packet(),
        "invalid_recipient": packet(recipient="other"),
        "invalid_payload": packet(payload={}),
        "unreachable": packet(metadata={"kind": "unreachable"}),
        "rejected": packet(metadata={"kind": "rejected"}),
    }[kind]


def fail(*args):
    raise RuntimeError("inert callback refusal")


def adapter(**changes):
    return {
        "channel": "inert", "recipient_recognizer": {"kind": "set", "members": {"target"}},
        "payload_contract": lambda value: "text" in value, "send": receipt,
        "test_fixture_generator": fixture, **changes,
    }


def registry(**changes):
    return register_channel(empty_registry(), adapter(**changes))


def test_registry():
    original = empty_registry()
    source = adapter()
    registered = register_channel(original, source)
    assert not registered_channels(original)
    assert registered_channels(registered) == frozenset({"inert"})
    source["recipient_recognizer"]["members"].clear()
    fetched = registered_channel(registered, "inert")
    assert fetched["recipient_recognizer"]["members"] == {"target"}
    assert set(fetched) == set(source)
    fetched["recipient_recognizer"].clear()
    fetched["send"] = fail
    assert registered_channel(registered, "inert")["recipient_recognizer"]["members"] == {"target"}
    assert registered_channel(registered, "inert")["send"] is receipt
    assert registered_channel(registered, "Inert") is None
    assert register_channel(registered, adapter())["code"] == "already_registered"
    for invalid in (None, {}, adapter(channel=""), adapter(send=None),
                    adapter(recipient_recognizer={"kind": "missing"}),
                    adapter(recipient_recognizer={"kind": "predicate", "fn": False})):
        assert adapter_is_valid(invalid) is False
        assert register_channel(original, invalid)["code"] == "invalid_adapter"


def test_delivery():
    sent = []
    def send(item):
        sent.append(item)
        return receipt(item)
    channels = registry(send=send)
    for malformed in (None, {}, packet(channel=""), packet(payload=[]), packet(metadata=None)):
        assert deliver(channels, malformed)["dispatch_category"] == "invalid_packet"
    assert deliver(channels, packet(channel="missing", recipient="other"))["dispatch_category"] == "unknown_channel"
    assert deliver(channels, packet(recipient="other", payload={}))["dispatch_category"] == "invalid_recipient"
    assert deliver(channels, packet(payload={}))["dispatch_category"] == "invalid_payload"
    assert sent == []
    item = packet()
    assert deliver(channels, item) == receipt(item)
    assert sent == [item]
    assert deliver(registry(recipient_recognizer={"kind": "predicate", "fn": fail}), item)["code"] == "adapter_exception"
    assert deliver(registry(recipient_recognizer={"kind": "predicate", "fn": lambda _: 1}), item)["code"] == "adapter_contract_violation"
    assert deliver(registry(payload_contract=fail), item)["code"] == "adapter_exception"
    assert deliver(registry(payload_contract=lambda _: 1), item)["code"] == "adapter_contract_violation"
    assert deliver(registry(send=fail), item)["code"] == "adapter_exception"
    for malformed in (None, {"ok": receipt(item)}, {**receipt(item), "channel": "other"},
                      {**receipt(item), "status": "queued"}, {**receipt(item), "delivered_at": "local"},
                      {**receipt(item), "is_err": False}, {**receipt(item), "external_ref": 1},
                      {**transport_fault(item, "unreachable"), "retryable": False},
                      {**transport_fault(item, "unreachable"), "dispatch_category": "adapter_error", "retryable": False}):
        assert deliver(registry(send=lambda _: malformed), item)["code"] == "adapter_contract_violation"
    def mutating_send(message):
        message["payload"]["text"] = "changed"
        return receipt(message)
    refused = deliver(registry(send=mutating_send), item)
    assert_fault_shape(refused, "adapter_contract_violation", "adapter_error", "server", False,
                       {"channel": "inert", "delivery_id": item["delivery_id"]})
    assert item == packet()

    class Uncopyable:
        def __deepcopy__(self, memo):
            raise ValueError("inert uncopyable data")

    refused = deliver(channels, packet(metadata={"bad": Uncopyable()}))
    assert_fault_shape(refused, "invalid_packet", "invalid_packet", "client", False,
                       {"channel": "inert", "delivery_id": item["delivery_id"]})
    assert sent == [item]
    expected = transport_fault(item, "timeout")
    assert deliver(registry(send=lambda _: expected), item) is expected



def assert_fault_shape(outcome, code, kind, category, retryable, detail):
    assert set(outcome) == {
        "is_err", "code", "message", "category", "results", "detail", "dispatch_category", "retryable"
    }
    assert outcome["is_err"] is True and outcome["results"] == []
    assert outcome["code"] == code and outcome["dispatch_category"] == kind
    assert outcome["category"] == category and outcome["retryable"] is retryable
    assert outcome["detail"] == detail
    assert type(outcome["message"]) is str and outcome["message"]


def test_fault_contract():
    base = {"channel": "inert", "delivery_id": "delivery-1"}
    expected = {
        "unknown_channel": ("server", False), "invalid_packet": ("client", False),
        "invalid_recipient": ("client", False), "invalid_payload": ("client", False),
        "rejected": ("client", False), "unreachable": ("server", True),
        "rate_limited": ("server", True), "timeout": ("server", True),
        "adapter_error": ("server", False),
    }
    assert honest_dispatch.DISPATCH_CATEGORIES == set(expected)
    assert honest_dispatch.RETRYABILITY == expected
    assert set(honest_dispatch.__all__) == {
        "deliver", "deliver_plan", "dispatch_honesty", "empty_registry", "register_channel",
        "registered_channel", "registered_channels",
    }
    channels = registry()
    assert_fault_shape(deliver(channels, None), "invalid_packet", "invalid_packet", "client", False, {})
    assert_fault_shape(deliver(channels, packet(channel="other")), "unknown_channel", "unknown_channel",
                       "server", False, {**base, "channel": "other", "registered_channels": frozenset({"inert"})})
    assert_fault_shape(deliver(channels, packet(recipient="other")), "invalid_recipient", "invalid_recipient",
                       "client", False, base)
    assert_fault_shape(deliver(channels, packet(payload={})), "invalid_payload", "invalid_payload", "client", False, base)
    assert_fault_shape(register_channel(channels, {}), "invalid_adapter", "adapter_error", "server", False, {})
    assert_fault_shape(register_channel(channels, adapter()), "already_registered", "adapter_error",
                       "server", False, {"channel": "inert"})
    for value in (None, "string"):
        assert_fault_shape(deliver_plan(channels, value), "invalid_packet", "invalid_packet", "client", False, {})
    for changed in ({"send": lambda _: None}, {"payload_contract": lambda _: 1},
                    {"recipient_recognizer": {"kind": "predicate", "fn": lambda _: 1}}):
        assert_fault_shape(deliver(registry(**changed), packet()), "adapter_contract_violation",
                           "adapter_error", "server", False, base)
    def empty_exception(*args):
        raise ValueError()
    assert deliver(registry(send=empty_exception), packet())["message"] == "ValueError"
    for status in {"delivered", "accepted"}:
        item = packet()
        valid = {**receipt(item), "status": status}
        assert deliver(registry(send=lambda _: valid), item) == valid
    for kind in {"rate_limited", "rejected", "unreachable", "timeout"}:
        item = packet()
        valid = transport_fault(item, kind)
        assert deliver(registry(send=lambda _: valid), item) == valid
    for change in ({"channel": "unexpected"}, {"delivery_id": "unexpected"}):
        outcome = transport_fault(packet(), "timeout")
        outcome["detail"].update(change)
        assert deliver(registry(send=lambda _: outcome), packet())["code"] == "adapter_contract_violation"


def test_verifier_rejects_incidental_success():
    def generate(kind, context):
        assert context is sentinel
        if kind in {"invalid_recipient", "invalid_payload"}:
            return packet(metadata={"kind": kind})
        return fixture(kind, context)
    def send(item):
        kind = item["metadata"].get("kind")
        return receipt(item) if kind is None else transport_fault(item, kind)
    sentinel = {}
    result = dispatch_honesty(adapter(send=send, test_fixture_generator=generate), sentinel)
    assert [case["passed"] for case in result["outcomes"]] == [True, False, False, True, True]
    assert result["passed"] is False and result["registration_fault"] is None
    fallback = dispatch_honesty(adapter(test_fixture_generator=fail), {})
    assert fallback["passed"] is False
    for observed in fallback["outcomes"]:
        assert set(observed) == {"fixture_class", "outcome", "passed"}
        assert observed["passed"] is False
        assert_fault_shape(observed["outcome"], "adapter_exception", "adapter_error", "server", False,
                           {"channel": "inert"})
    invalid = dispatch_honesty({}, {})
    assert invalid == {"passed": False, "outcomes": [], "registration_fault": invalid["registration_fault"]}
    assert_fault_shape(invalid["registration_fault"], "invalid_adapter", "adapter_error", "server", False, {})
    def with_timeout(item):
        return transport_fault(item, "timeout") if item["metadata"].get("kind") == "unreachable" else send(item)
    assert dispatch_honesty(adapter(send=with_timeout), {})["passed"]
    wrong = dispatch_honesty(adapter(send=lambda item: transport_fault(item, "timeout")), {})
    assert wrong["outcomes"][0]["passed"] is False

def test_plan():
    channels = registry()
    for malformed in (None, "packet", b"packet", bytearray()):
        assert deliver_plan(channels, malformed)["dispatch_category"] == "invalid_packet"
    for flags in product((True, False), repeat=3):
        items = [packet(delivery_id=str(i), recipient="target" if ok else "other")
                 for i, ok in enumerate(flags)]
        plan = deliver_plan(channels, items)
        expected = Counter(flags)
        assert plan["delivered_count"] == expected[True]
        assert plan["failed_count"] == expected[False]
        assert len(plan["outcomes"]) == len(items)
        for item, outcome in zip(items, plan["outcomes"], strict=True):
            assert outcome.get("delivery_id", outcome.get("detail", {}).get("delivery_id")) == item["delivery_id"]
    assert deliver_plan(channels, []) == {"outcomes": [], "delivered_count": 0, "failed_count": 0}


def test_verifier():
    sent = []
    def send(item):
        sent.append(item)
        kind = item["metadata"].get("kind")
        return receipt(item) if kind is None else transport_fault(item, kind)
    result = dispatch_honesty(adapter(send=send), {})
    assert result["passed"]
    assert [case["fixture_class"] for case in result["outcomes"]] == [
        "valid", "invalid_recipient", "invalid_payload", "unreachable", "rejected"
    ]
    assert len(sent) == 3
    assert not dispatch_honesty(adapter(), {})["passed"]
    assert not dispatch_honesty(adapter(test_fixture_generator=fail), {})["passed"]
    assert dispatch_honesty({}, {})["registration_fault"]["code"] == "invalid_adapter"


def test_callback_order():
    calls = []

    def recognize_recipient(recipient):
        calls.append(("recipient", recipient))
        return True

    def check_payload(payload):
        calls.append(("payload", payload))
        return True

    def send(item):
        calls.append(("send", item["delivery_id"]))
        return receipt(item)

    item = packet()
    channels = registry(
        recipient_recognizer={"kind": "predicate", "fn": recognize_recipient},
        payload_contract=check_payload,
        send=send,
    )
    assert deliver(channels, item) == receipt(item)
    assert calls == [
        ("recipient", item["recipient"]),
        ("payload", item["payload"]),
        ("send", item["delivery_id"]),
    ]


if __name__ == "__main__":
    for check in (test_registry, test_delivery, test_plan, test_verifier, test_fault_contract,
                  test_verifier_rejects_incidental_success, test_callback_order):
        check()
        print(f"{check.__name__}: passed")
