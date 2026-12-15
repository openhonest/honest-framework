# Committed delivery handoff through the host’s Dispatch registry.

from honest_dispatch import deliver_plan

from .faults import alerts_fault


# inherits: hd=python/honest-alerts/honest-alerts-delivery.hd::deliver_pending -> feature=python/honest-alerts/features/honest-alerts.feature::deliver_pending exposes the ordered delivery handoff -> test=python/honest-alerts/conformance/laws_delivery_handoff.py::probe_deliver_pending
# hd: deliver_pending
def deliver_pending(rows, messages, cutoff, registry, metadata):
    return run_handoff(rows, messages, cutoff, registry, metadata)


# inherits: hd=python/honest-alerts/honest-alerts-delivery.hd::run_handoff -> feature=python/honest-alerts/features/honest-alerts.feature::run_handoff stops before dispatch when preparation fails -> test=python/honest-alerts/conformance/laws_delivery_handoff.py::probe_run_handoff
# hd: run_handoff
def run_handoff(rows, messages, cutoff, registry, metadata):
    packets = build_packets(rows, messages, cutoff, metadata)
    match packets:
        case {"is_err": True}:
            return packets
    outcomes = handoff_plan(registry, packets)["outcomes"]
    return [delivery_event(packet, outcomes[index]) for index, packet in enumerate(packets)]


# inherits: hd=python/honest-alerts/honest-alerts-delivery.hd::build_packets -> feature=python/honest-alerts/features/honest-alerts.feature::build_packets selects due rows and preserves their delivery data -> test=python/honest-alerts/conformance/laws_delivery_handoff.py::probe_build_packets
# hd: build_packets
def build_packets(rows, messages, cutoff, metadata):
    packets = []
    for row in rows:
        match row["status"] != "pending" or row["deliver_at"] > cutoff:
            case True:
                continue
        message_id = row["message_id"]
        message = messages.get(message_id)
        match message:
            case None:
                found_message_id = None
            case _:
                found_message_id = message["message_id"]
        match found_message_id != message_id:
            case True:
                return alerts_fault(
                    "delivery_message_unavailable",
                    "Load the matching alert.sent Message before handing off this delivery.",
                    "server",
                    {"delivery_id": row["delivery_id"], "message_id": message_id,
                     "found_message_id": found_message_id},
                )
        packets.append({
            "delivery_id": row["delivery_id"],
            "message_id": message_id,
            "channel": row["channel"],
            "recipient": row["recipient"],
            "payload": message["payload"],
            "metadata": {**metadata, "route_id": row["route_id"]},
        })
    return packets


# inherits: hd=python/honest-alerts/honest-alerts-delivery.hd::handoff_plan -> feature=python/honest-alerts/features/honest-alerts.feature::handoff_plan passes the packet sequence through Dispatch -> test=python/honest-alerts/conformance/laws_delivery_handoff.py::probe_handoff_plan
# hd: handoff_plan
def handoff_plan(registry, packets):
    return deliver_plan(registry, packets)


# inherits: hd=python/honest-alerts/honest-alerts-delivery.hd::delivery_event -> feature=python/honest-alerts/features/honest-alerts.feature::delivery_event preserves receipts and causes -> test=python/honest-alerts/conformance/laws_delivery_handoff.py::probe_delivery_event
# hd: delivery_event
def delivery_event(packet, outcome):
    match outcome:
        case {"is_err": True}:
            event_type = "alert.delivery_failed"
            status, delivered_at, external_ref, cause = "failed", None, None, outcome
        case _:
            event_type = "alert.delivered"
            status = outcome["status"]
            delivered_at = outcome["delivered_at"]
            external_ref = outcome["external_ref"]
            cause = None
    return {
        "event_type": event_type,
        "payload": {
            "delivery_id": packet["delivery_id"],
            "message_id": packet["message_id"],
            "channel": packet["channel"],
            "route_id": packet["metadata"]["route_id"],
            "status": status,
            "delivered_at": delivered_at,
            "external_ref": external_ref,
            "cause": cause,
        },
    }
