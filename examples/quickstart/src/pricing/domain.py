# Pure closed-table scaled-integer discount calculation (0 floats, 0 branches, 0 loops, 0 silent fallbacks).

from types import MappingProxyType

RATES_BPS = MappingProxyType({"free": 0, "pro": 1500, "enterprise": 3000})


def _no_match_tier(tier: str) -> dict:
    return {
        "is_err": True,
        "code": "tier_invalid",
        "message": f"discount_for: expected tier in ('free', 'pro', 'enterprise'), received {tier!r}",
    }


def round_half_up(numerator: int, denominator: int) -> int:
    return (numerator + denominator // 2) // denominator


def discount_for(tier: str, amount_cents: int) -> dict:
    checks = (
        (amount_cents < 0, lambda: {
            "is_err": True,
            "code": "amount_negative",
            "message": f"discount_for: expected amount_cents >= 0, received {amount_cents!r}",
        }),
        (tier not in RATES_BPS, lambda: _no_match_tier(tier)),
    )
    failed = next(filter(lambda pair: pair[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: (
            lambda discount_cents: {
                "tier": tier,
                "rate_bps": RATES_BPS[tier],
                "amount_cents": amount_cents,
                "discount_cents": discount_cents,
                "net_cents": amount_cents - discount_cents,
            }
        )(round_half_up(amount_cents * RATES_BPS[tier], 10000)),
    }[failed is not None]()
