"""Transport-independent last-mile delivery through registered adapters."""

from collections.abc import Sequence
from copy import deepcopy
from datetime import datetime, timedelta
from types import MappingProxyType

from honest_type import is_fault, recognize

from .registry import (
    DISPATCH_CATEGORIES, RETRYABILITY, dispatch_fault, empty_registry,
    register_channel, registered_channel, registered_channels,
)


RECEIPT_STATUSES = frozenset({"delivered", "accepted"})
FIXTURE_CLASSES = ("valid", "invalid_recipient", "invalid_payload", "unreachable", "rejected")
_EXPECTED_FAULTS = MappingProxyType({
    "invalid_recipient": frozenset({"invalid_recipient"}),
    "invalid_payload": frozenset({"invalid_payload"}),
    "unreachable": frozenset({"unreachable", "timeout"}),
    "rejected": frozenset({"rejected"}),
})
__all__ = [
    "deliver", "deliver_plan", "dispatch_honesty", "empty_registry", "register_channel",
    "registered_channel", "registered_channels",
]


# inherits: hd=python/honest-dispatch/honest-dispatch.hd::packet_is_valid -> feature=specs/features/honest-dispatch.feature::packet_is_valid admits only structurally valid packets -> test=python/honest-dispatch/conformance/run_conformance.py::test_delivery
# hd: packet_is_valid
def packet_is_valid(packet):
    match packet:
        case {
            "delivery_id": str() as delivery_id, "message_id": str() as message_id,
            "channel": str() as channel, "recipient": _, "payload": dict(), "metadata": dict(),
        }:
            return bool(delivery_id and message_id and channel)
        case _:
            return False


# inherits: hd=python/honest-dispatch/honest-dispatch.hd::checked_outcome -> feature=specs/features/honest-dispatch.feature::checked_outcome checks the adapter outcome against the packet -> test=python/honest-dispatch/conformance/run_conformance.py::test_delivery
# hd: checked_outcome
def checked_outcome(packet, outcome):
    detail = {"channel": packet["channel"], "delivery_id": packet["delivery_id"]}
    violation = dispatch_fault(
        "adapter_error", "adapter_contract_violation", "Invalid transport outcome.", detail
    )
    match outcome:
        case {
            "is_err": True, "code": str(), "message": str(), "category": category, "results": [],
            "detail": {"channel": channel, "delivery_id": delivery_id},
            "dispatch_category": str() as kind, "retryable": bool() as retryable,
        }:
            match (kind in DISPATCH_CATEGORIES and kind != "adapter_error" and channel == packet["channel"] and delivery_id == packet["delivery_id"]
                   and (category, retryable) == RETRYABILITY[kind] and is_fault(outcome)):
                case True:
                    return outcome
        case {
            "delivery_id": delivery_id, "message_id": message_id, "channel": channel,
            "status": str() as status, "delivered_at": str() as stamp, "external_ref": str() | None,
        }:
            try:  # honest: ignore HC-P002: validate the adapter-supplied timestamp at the return contract
                utc = datetime.fromisoformat(stamp).utcoffset() == timedelta(0)
            except ValueError:
                utc = False
            match (not is_fault(outcome) and delivery_id == packet["delivery_id"] and message_id == packet["message_id"]
                   and channel == packet["channel"] and status in RECEIPT_STATUSES and utc):
                case True:
                    return outcome
    return violation


# inherits: hd=python/honest-dispatch/honest-dispatch.hd::invoke_adapter -> feature=specs/features/honest-dispatch.feature::invoke_adapter contains callback exceptions at the boundary -> test=python/honest-dispatch/conformance/run_conformance.py::test_delivery
# hd: invoke_adapter
def invoke_adapter(callback, args):
    try:
        return False, callback(*args)
    except Exception as error:
        return True, str(error) or type(error).__name__


# inherits: hd=python/honest-dispatch/honest-dispatch.hd::dispatch_packet -> feature=specs/features/honest-dispatch.feature::dispatch_packet applies the ordered delivery checks -> test=python/honest-dispatch/conformance/run_conformance.py::test_delivery
# hd: dispatch_packet
def dispatch_packet(registry, packet):
    # inherits: feature=python/honest-dispatch/features/honest-dispatch.feature::dispatch_packet orders adapter checks before transport -> test=python/honest-dispatch/conformance/run_conformance.py::test_callback_order
    def _packet_steps(registry, packet):
        match packet_is_valid(packet):
            case False:
                return dispatch_fault("invalid_packet", "invalid_packet", "Malformed delivery packet.", {})
        channel = packet["channel"]
        detail = {"channel": channel, "delivery_id": packet["delivery_id"]}
        adapter = registered_channel(registry, channel)
        match adapter:
            case None:
                return dispatch_fault(
                    "unknown_channel", "unknown_channel", "No adapter is registered for the channel.",
                    {**detail, "registered_channels": registered_channels(registry)},
                )
        match (yield recognize, (packet["recipient"], adapter["recipient_recognizer"])):
            case True, error:
                return dispatch_fault("adapter_error", "adapter_exception", error, detail)
            case False, False:
                return dispatch_fault("invalid_recipient", "invalid_recipient", "Recipient was refused.", detail)
            case False, True:
                pass
            case _:
                return dispatch_fault(
                    "adapter_error", "adapter_contract_violation", "Recognizer must answer a boolean.", detail
                )
        match (yield adapter["payload_contract"], (packet["payload"],)):
            case True, error:
                return dispatch_fault("adapter_error", "adapter_exception", error, detail)
            case False, False:
                return dispatch_fault("invalid_payload", "invalid_payload", "Payload was refused.", detail)
            case False, True:
                pass
            case _:
                return dispatch_fault(
                    "adapter_error", "adapter_contract_violation", "Payload contract must answer a boolean.", detail
                )
        raised, outbound = yield deepcopy, (packet,)
        match raised:
            case True:
                return dispatch_fault("invalid_packet", "invalid_packet", "Delivery packet cannot be copied.", detail)
        raised, outcome = yield adapter["send"], (outbound,)
        match outbound == packet:
            case False:
                return dispatch_fault(
                    "adapter_error", "adapter_contract_violation", "Transport modified the delivery packet.", detail
                )
        match raised:
            case True:
                return dispatch_fault("adapter_error", "adapter_exception", outcome, detail)
            case _:
                return checked_outcome(packet, outcome)

    return _packet_steps(registry, packet)


# inherits: hd=python/honest-dispatch/honest-dispatch.hd::deliver -> feature=specs/features/honest-dispatch.feature::deliver hands a single packet to delivery -> test=python/honest-dispatch/conformance/run_conformance.py::test_delivery
# hd: deliver
def deliver(registry, packet):
    return _run_dispatch(dispatch_packet, registry, packet)


# inherits: hd=python/honest-dispatch/honest-dispatch.hd::execute_plan -> feature=specs/features/honest-dispatch.feature::execute_plan collects all independent outcomes -> test=python/honest-dispatch/conformance/run_conformance.py::test_plan
# hd: execute_plan
def execute_plan(registry, packets):
    # inherits: feature=python/honest-dispatch/features/honest-dispatch.feature::execute_plan retains an outcome per input packet -> test=python/honest-dispatch/conformance/run_conformance.py::test_plan
    def _plan_steps(registry, packets):
        match packets:
            case str() | bytes() | bytearray():
                return dispatch_fault("invalid_packet", "invalid_packet", "Plan must be a packet sequence.", {})
            case Sequence():
                outcomes = []
                for packet in packets:
                    outcomes.append((yield from dispatch_packet(registry, packet)))
                failed = sum(map(is_fault, outcomes))
                return {"outcomes": outcomes, "delivered_count": len(outcomes) - failed, "failed_count": failed}
            case _:
                return dispatch_fault("invalid_packet", "invalid_packet", "Plan must be a packet sequence.", {})

    return _plan_steps(registry, packets)


# inherits: hd=python/honest-dispatch/honest-dispatch.hd::deliver_plan -> feature=specs/features/honest-dispatch.feature::deliver_plan runs every delivery independently in order -> test=python/honest-dispatch/conformance/run_conformance.py::test_plan
# hd: deliver_plan
def deliver_plan(registry, packets):
    return _run_dispatch(execute_plan, registry, packets)


# inherits: hd=python/honest-dispatch/honest-dispatch.hd::verify_adapter -> feature=specs/features/honest-dispatch.feature::verify_adapter checks the outcomes of all five fixtures -> test=python/honest-dispatch/conformance/run_conformance.py::test_verifier
# hd: verify_adapter
def verify_adapter(adapter, context):
    # inherits: feature=python/honest-dispatch/features/honest-dispatch.feature::verify_adapter observes every declared fixture class -> test=python/honest-dispatch/conformance/run_conformance.py::test_verifier
    def _fixture_steps(adapter, context):
        registry = register_channel(empty_registry(), adapter)
        match is_fault(registry):
            case True:
                return {"passed": False, "outcomes": [], "registration_fault": registry}
        outcomes = []
        for name in FIXTURE_CLASSES:
            seen = []
            instrumented = {**adapter, "send": lambda packet: (seen.append(packet), adapter["send"](packet))[1]}
            fixture_registry = register_channel(empty_registry(), instrumented)
            raised, item = yield adapter["test_fixture_generator"], (name, context)
            match raised:
                case True:
                    outcome = dispatch_fault("adapter_error", "adapter_exception", item, {"channel": adapter["channel"]})
                case _:
                    outcome = yield from dispatch_packet(fixture_registry, item)
            match name:
                case "valid":
                    passed = not is_fault(outcome) and len(seen) == 1
                case "invalid_recipient" | "invalid_payload":
                    passed = is_fault(outcome) and outcome["dispatch_category"] in _EXPECTED_FAULTS[name] and not seen
                case _:
                    passed = is_fault(outcome) and outcome["dispatch_category"] in _EXPECTED_FAULTS[name] and len(seen) == 1
            outcomes.append({"fixture_class": name, "passed": passed, "outcome": outcome})
        return {"passed": all(map(lambda entry: entry["passed"], outcomes)),
                "outcomes": outcomes, "registration_fault": None}

    return _fixture_steps(adapter, context)


# inherits: hd=python/honest-dispatch/honest-dispatch.hd::dispatch_honesty -> feature=specs/features/honest-dispatch.feature::dispatch_honesty reports the adapter fixture outcomes -> test=python/honest-dispatch/conformance/run_conformance.py::test_verifier
# hd: dispatch_honesty
def dispatch_honesty(adapter, context):
    return _run_dispatch(verify_adapter, adapter, context)


# inherits: hd=python/honest-dispatch/honest-dispatch.hd::_run_dispatch -> feature=python/honest-dispatch/features/honest-dispatch.feature::_run_dispatch resumes delivery with each observed callback result -> test=python/honest-dispatch/conformance/run_conformance.py::test_callback_order
# hd: _run_dispatch
def _run_dispatch(prepare, subject, value):
    # The terminal pair carries the result in place of callback arguments.
    # inherits: feature=python/honest-dispatch/features/honest-dispatch.feature::_run_dispatch yields the completed delivery result -> test=python/honest-dispatch/conformance/run_conformance.py::test_delivery
    def include_result(steps):
        yield None, (yield from steps)

    program = include_result(prepare(subject, value))
    result = None
    while (request := program.send(result))[0] is not None:
        callback, args = request
        result = invoke_adapter(callback, args)
    return request[1]
