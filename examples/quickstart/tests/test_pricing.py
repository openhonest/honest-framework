# Exhaustive closed-domain + scaled-integer + boundary + fault + route tests.

from pricing.domain import _no_match_tier, discount_for, round_half_up
from pricing.routes import route_table


def test_round_half_up_exact_boundaries():
    assert round_half_up(4999, 10000) == 0
    assert round_half_up(5000, 10000) == 1
    assert round_half_up(15000, 10000) == 2
    assert round_half_up(14999, 10000) == 1


def test_discount_for_all_closed_tiers():
    free = discount_for("free", 10000)
    assert free == {
        "tier": "free",
        "rate_bps": 0,
        "amount_cents": 10000,
        "discount_cents": 0,
        "net_cents": 10000,
    }

    pro = discount_for("pro", 10000)
    assert pro == {
        "tier": "pro",
        "rate_bps": 1500,
        "amount_cents": 10000,
        "discount_cents": 1500,
        "net_cents": 8500,
    }

    ent = discount_for("enterprise", 20000)
    assert ent == {
        "tier": "enterprise",
        "rate_bps": 3000,
        "amount_cents": 20000,
        "discount_cents": 6000,
        "net_cents": 14000,
    }

    zero = discount_for("pro", 0)
    assert zero == {
        "tier": "pro",
        "rate_bps": 1500,
        "amount_cents": 0,
        "discount_cents": 0,
        "net_cents": 0,
    }

    half_up = discount_for("pro", 1031)
    assert half_up == {
        "tier": "pro",
        "rate_bps": 1500,
        "amount_cents": 1031,
        "discount_cents": 155,
        "net_cents": 876,
    }
    assert half_up["discount_cents"] + half_up["net_cents"] == half_up["amount_cents"]


def test_discount_for_no_match_fault():
    res = discount_for("enterprize", 10000)
    assert res["is_err"] is True
    assert res["code"] == "tier_invalid"
    assert "discount_for" in res["message"]
    assert "enterprize" in res["message"]

    direct = _no_match_tier("vip")
    assert direct["is_err"] is True
    assert direct["code"] == "tier_invalid"
    assert "vip" in direct["message"]


def test_discount_for_negative_amount_fault():
    res = discount_for("pro", -1)
    assert res["is_err"] is True
    assert res["code"] == "amount_negative"
    assert "discount_for" in res["message"]
    assert "-1" in res["message"]


def test_route_table_declares_htmx_endpoints():
    assert route_table() == [
        {"method": "GET", "path": "/", "chain": "pricing_page"},
        {"method": "POST", "path": "/quote", "chain": "quote_fragment"},
    ]
