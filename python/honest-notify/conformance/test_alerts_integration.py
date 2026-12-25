"""Live zero-mock integration proof: honest-notify -> honest-alerts -> honest-observe on SQLite."""

from __future__ import annotations

import asyncio
import json
import sqlite3
import time

import honest_alerts as HA
import honest_observe as HO
from honest_notify.domain import evaluate_notify_workflow, normalize_provider_feedback


async def run_live_notify_alerts_roundtrip() -> dict:
    conn = sqlite3.connect(":memory:", isolation_level=None)
    obs_schema = HO.event_log_schema()
    obs_table = obs_schema["table"]
    obs_cols = ", ".join(
        f"{c} INTEGER" if c == "sequence" else f"{c} TEXT"
        for c in obs_schema["columns"]
    )
    conn.execute(f"CREATE TABLE IF NOT EXISTS {obs_table} ({obs_cols})")
    for t in HA.alert_tables_schema():
        tbl = t["table"]
        cols = ", ".join(
            f"{c} INTEGER" if c in ("priority", "deliver_at") else f"{c} TEXT"
            for c in t["columns"]
        )
        conn.execute(f"CREATE TABLE IF NOT EXISTS {tbl} ({cols})")

    ctx = {
        "sender": {"type": "framework", "id": "honest-notify", "tenant_id": "t-1"},
        "auth": {"caller_id": "notify-svc", "session_id": "s-1"},
        "meta": {"release": "v1.7"},
    }

    reg = await HA.register_message_type(
        "notify.transactional.password_reset", ["v1"], ctx, conn
    )
    assert reg == {
        "message_type": "notify.transactional.password_reset",
        "message_versions": ["v1"],
    }, reg
    conn.execute(
        "INSERT INTO alert_routes (route_id, message_type, sender_type, channels, escalation, priority) VALUES (?, ?, ?, ?, ?, ?)",
        (
            "r-notify-tx",
            "notify.transactional.*",
            None,
            json.dumps(
                [
                    {
                        "channel": "email",
                        "recipient_spec": None,
                        "template_id": "tx-email",
                        "delay_seconds": 0,
                    }
                ]
            ),
            None,
            1,
        ),
    )

    # Scenario A: Transactional email -> allowed even when marketing muted & during quiet hours -> handed off to honest-alerts.send()
    plan_a = evaluate_notify_workflow(
        {
            "events": [
                {"kind": "mute_category", "category": "marketing"},
                {"kind": "set_locale", "locale": "fr"},
            ],
            "request": {
                "user_id": "u-42",
                "template_key": "password_reset",
                "channel": "email",
                "category": "transactional",
                "local_hour": 23,
            },
        }
    )
    assert (
        plan_a["action"] == "send_via_alerts"
        and plan_a["locale"] == "fr"
        and plan_a["delay_seconds"] == 0
    ), plan_a

    ho = plan_a["alerts_handoff"]
    recipient = {**ho["recipient"], "tenant_id": "t-1"}
    opts = {
        "message_version": "v1",
        "subject_label_id": "notify.password_reset.subject",
        "body_label_id": "notify.password_reset.body",
        "channel": ho["channel"],
        "dom_surface": None,
        "dom_target": None,
        "reply_options": None,
        "termination": {
            "condition": "acknowledged",
            "ttl_seconds": None,
            "event_type": None,
            "event_filter": None,
        },
        "ack_scope": "actor",
    }
    sent = await HA.send(
        ho["message_type"], recipient, {"locale": plan_a["locale"]}, opts, ctx, conn
    )
    assert sent == {"delivered": 1}, sent

    deliv_rows = conn.execute(
        "SELECT message_id, route_id, channel, status FROM alert_deliveries"
    ).fetchall()
    assert (
        len(deliv_rows) == 1
        and deliv_rows[0][2] == "email"
        and deliv_rows[0][3] == "pending"
    ), deliv_rows

    ev_rows = conn.execute(f"SELECT event_type, payload FROM {obs_table}").fetchall()
    assert len(ev_rows) == 1 and ev_rows[0][0] == "alert.sent", ev_rows
    obs_events = [
        {"event_type": et, "payload": json.loads(pl), "timestamp": int(time.time())}
        for et, pl in ev_rows
    ]
    inbox = HA.mailbox(recipient, int(time.time()) + 10, obs_events, None)
    assert (
        len(inbox) == 1
        and inbox[0]["message_type"] == "notify.transactional.password_reset"
    ), inbox

    # Scenario B: External provider spam_complaint -> normalize_provider_feedback -> suppresses marketing email
    fb_ev = normalize_provider_feedback({"signal": "spam_complaint", "channel": "email"})
    assert fb_ev == {
        "kind": "unsubscribe_all",
        "channel": "email",
        "suppress_address": True,
    }, fb_ev
    plan_b = evaluate_notify_workflow(
        {
            "events": [fb_ev],
            "request": {
                "user_id": "u-42",
                "template_key": "promo_q4",
                "channel": "email",
                "category": "marketing",
                "local_hour": 14,
            },
        }
    )
    assert (
        plan_b["action"] == "suppress" and plan_b["reason"] == "unsubscribed_all"
    ), plan_b

    # Scenario C: Daily digest preference -> batch_for_digest
    plan_c = evaluate_notify_workflow(
        {
            "events": [{"kind": "set_cadence", "cadence": "daily"}],
            "request": {
                "user_id": "u-42",
                "template_key": "activity_digest",
                "channel": "email",
                "category": "digest",
                "local_hour": 14,
            },
        }
    )
    assert (
        plan_c["action"] == "batch_for_digest" and plan_c["cadence"] == "daily"
    ), plan_c

    return {
        "delivered": sent["delivered"],
        "deliveries_rows": len(deliv_rows),
        "observe_events": len(ev_rows),
        "mailbox_pending": len(inbox),
        "suppressed_reason": plan_b["reason"],
        "digest_action": plan_c["action"],
    }


def test_live_notify_alerts_observe_sqlite_roundtrip() -> None:
    res = asyncio.run(run_live_notify_alerts_roundtrip())
    assert res["delivered"] == 1
    assert res["deliveries_rows"] == 1
    assert res["observe_events"] == 1
    assert res["mailbox_pending"] == 1
    assert res["suppressed_reason"] == "unsubscribed_all"
    assert res["digest_action"] == "batch_for_digest"


if __name__ == "__main__":
    print(json.dumps(asyncio.run(run_live_notify_alerts_roundtrip()), indent=2))
