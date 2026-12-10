"""honest-test conformance: compute_expected_status maps a token class to its HTTP status.

Spec section 4.7, feature "compute_expected_status maps one token class to its expected HTTP
status", .hd compute_expected_status. malformed expects 401. revoked, expired, missing and forged
expect the override's entry or 401.
"""

from honest_test import compute_expected_status


def probe_compute_expected_status():
    bad = []

    for token_class in ("revoked", "expired", "missing", "forged"):
        got = compute_expected_status(token_class, {})
        if got != 401:
            bad.append(f"{token_class} is an unauthenticated fault and must map to 401, got {got!r}")

    for override in ({}, {"malformed": 400}):
        malformed = compute_expected_status("malformed", override)
        if malformed != 401:
            bad.append(f"malformed must expect 401, got {malformed!r}")
    overridden = compute_expected_status("revoked", {"revoked": 403})
    if overridden != 403:
        bad.append(f"an override entry must be the expected status, got {overridden!r}")

    return bad


def run():
    messages = probe_compute_expected_status()
    for message in messages:
        print(f"FAIL HT-probe [compute_expected_status]: {message}")
    print(f"compute_expected_status: {'passed' if not messages else f'{len(messages)} failed'}")
    return 0 if not messages else 1


if __name__ == "__main__":
    raise SystemExit(run())
