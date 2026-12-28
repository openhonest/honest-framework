"""Exhaustive closed-domain + boundary + fault tests for the quickstart pricing module."""

from pricing.domain import _no_match_tier, discount_for


def test_discount_for_all_closed_tiers():
    free = discount_for("free", 100.0)
    assert free == {"tier": "free", "rate": 0.0, "discount": 0.0, "net": 100.0}

    pro = discount_for("pro", 100.0)
    assert pro == {"tier": "pro", "rate": 0.15, "discount": 15.0, "net": 85.0}

    ent = discount_for("enterprise", 200.0)
    assert ent == {"tier": "enterprise", "rate": 0.30, "discount": 60.0, "net": 140.0}

    zero = discount_for("pro", 0.0)
    assert zero == {"tier": "pro", "rate": 0.15, "discount": 0.0, "net": 0.0}

    fractional = discount_for("pro", 10.31)
    assert fractional == {"tier": "pro", "rate": 0.15, "discount": 1.55, "net": 8.76}


def test_discount_for_no_match_fault():
    res = discount_for("enterprize", 100.0)
    assert res["is_err"] is True
    assert res["code"] == "tier_invalid"
    assert "discount_for" in res["message"]
    assert "enterprize" in res["message"]

    direct = _no_match_tier("vip")
    assert direct["is_err"] is True
    assert direct["code"] == "tier_invalid"
    assert "vip" in direct["message"]


def test_discount_for_negative_amount_fault():
    res = discount_for("pro", -0.01)
    assert res["is_err"] is True
    assert res["code"] == "amount_negative"
    assert "discount_for" in res["message"]
    assert "-0.01" in res["message"]
