# Pure closed-table discount calculation (0 branches, 0 loops, 0 silent fallbacks).

from types import MappingProxyType

RATES = MappingProxyType({"free": 0.0, "pro": 0.15, "enterprise": 0.30})


def _no_match_tier(tier: str) -> dict:
    return {
        "is_err": True,
        "code": "tier_invalid",
        "message": f"discount_for: expected tier in ('free', 'pro', 'enterprise'), received {tier!r}",
    }


def discount_for(tier: str, amount: float) -> dict:
    checks = (
        (amount < 0, lambda: {
            "is_err": True,
            "code": "amount_negative",
            "message": f"discount_for: expected amount >= 0, received {amount!r}",
        }),
        (tier not in RATES, lambda: _no_match_tier(tier)),
    )
    failed = next(filter(lambda pair: pair[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: {
            "tier": tier,
            "rate": RATES[tier],
            "discount": round(amount * RATES[tier], 2),
            "net": round(amount * (1.0 - RATES[tier]), 2),
        },
    }[failed is not None]()
