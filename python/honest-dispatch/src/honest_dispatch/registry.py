"""Pure value registry for explicitly registered delivery channels."""

from types import MappingProxyType

from honest_type import fault


RETRYABILITY = MappingProxyType({
    "unknown_channel": ("server", False),
    "invalid_packet": ("client", False),
    "invalid_recipient": ("client", False),
    "invalid_payload": ("client", False),
    "rejected": ("client", False),
    "unreachable": ("server", True),
    "rate_limited": ("server", True),
    "timeout": ("server", True),
    "adapter_error": ("server", False),
})
DISPATCH_CATEGORIES = frozenset(RETRYABILITY)

# inherits: hd=python/honest-dispatch/honest-dispatch-registry.hd::dispatch_fault -> feature=specs/features/honest-dispatch.feature::dispatch_fault returns the classified bare failure -> test=python/honest-dispatch/conformance/run_conformance.py::test_delivery
# hd: dispatch_fault
def dispatch_fault(kind, code, message, detail):
    category, retryable = RETRYABILITY[kind]
    return {
        **fault(code, message, category, [], detail),
        "dispatch_category": kind,
        "retryable": retryable,
    }


# inherits: hd=python/honest-dispatch/honest-dispatch-registry.hd::empty_registry -> feature=specs/features/honest-dispatch.feature::empty_registry starts with an empty value registry -> test=python/honest-dispatch/conformance/run_conformance.py::test_registry
# hd: empty_registry
def empty_registry():
    return MappingProxyType({})


# inherits: hd=python/honest-dispatch/honest-dispatch-registry.hd::adapter_is_valid -> feature=specs/features/honest-dispatch.feature::adapter_is_valid checks the required adapter contract -> test=python/honest-dispatch/conformance/run_conformance.py::test_registry
# hd: adapter_is_valid
def adapter_is_valid(adapter):
    match adapter:
        case {
            "channel": str() as channel, "recipient_recognizer": recognizer,
            "payload_contract": check, "send": send, "test_fixture_generator": fixtures,
        }:
            match bool(channel and callable(check) and callable(send) and callable(fixtures)), recognizer:
                case True, {"kind": "set", "members": set() | frozenset()}:
                    return True
                case True, {"kind": "predicate", "fn": predicate}:
                    return callable(predicate)
                case _:
                    return False
        case _:
            return False


# inherits: hd=python/honest-dispatch/honest-dispatch-registry.hd::register_channel -> feature=specs/features/honest-dispatch.feature::register_channel registers without mutating either registry -> test=python/honest-dispatch/conformance/run_conformance.py::test_registry
# hd: register_channel
def register_channel(registry, adapter):
    match adapter_is_valid(adapter):
        case True:
            pass
        case _:
            return dispatch_fault("adapter_error", "invalid_adapter", "Malformed channel adapter.", {})
    channel = adapter["channel"]
    match channel in registry:
        case True:
            return dispatch_fault(
                "adapter_error", "already_registered", "Channel is already registered.", {"channel": channel}
            )
    recognizer = adapter["recipient_recognizer"]
    match recognizer:
        case {"kind": "set", "members": members}:
            recognizer = {"kind": "set", "members": frozenset(members)}
    snapshot = {**adapter, "recipient_recognizer": MappingProxyType(dict(recognizer))}
    return MappingProxyType({**registry, channel: MappingProxyType(snapshot)})


# inherits: hd=python/honest-dispatch/honest-dispatch-registry.hd::registered_channel -> feature=specs/features/honest-dispatch.feature::registered_channel returns the exact channel or nothing -> test=python/honest-dispatch/conformance/run_conformance.py::test_registry
# hd: registered_channel
def registered_channel(registry, channel):
    adapter = registry.get(channel)
    match adapter:
        case None:
            return None
    return {**adapter, "recipient_recognizer": dict(adapter["recipient_recognizer"])}


# inherits: hd=python/honest-dispatch/honest-dispatch-registry.hd::registered_channels -> feature=specs/features/honest-dispatch.feature::registered_channels returns the registered channel set -> test=python/honest-dispatch/conformance/run_conformance.py::test_registry
# hd: registered_channels
def registered_channels(registry):
    return frozenset(registry)
