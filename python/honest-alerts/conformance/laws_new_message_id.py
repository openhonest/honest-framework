# scenario: new_message_id
# inherits: hd=python/honest-alerts/honest-alerts.hd::new_message_id -> feature=specs/features/honest-alerts.feature::new_message_id
"""Check the parts returned by the live message ID reader."""

import time

from honest_alerts import new_message_id


def probe_new_message_id():
    """The reader returns UTC milliseconds and two independently sampled unsigned values."""
    before = time.time_ns() // 1_000_000
    parts = [new_message_id() for _ in range(128)]
    after = time.time_ns() // 1_000_000
    failures = []
    for sample in parts:
        if not isinstance(sample, dict) or set(sample) != {"unix_ms", "random_a", "random_b"}:
            return [f"expected a MessageIdParts record, got {sample!r}"]
        if type(sample["unix_ms"]) is not int or not before <= sample["unix_ms"] <= after:
            failures.append(f"expected UTC milliseconds in [{before}, {after}], got {sample['unix_ms']!r}")
        for field, width in (("random_a", 16), ("random_b", 64)):
            value = sample[field]
            if type(value) is not int or not 0 <= value < 2**width:
                failures.append(f"expected an unsigned {width}-bit {field}, got {value!r}")

    if failures:
        return failures
    for field, width in (("random_a", 16), ("random_b", 64)):
        values = {sample[field] for sample in parts}
        if len(values) < 2:
            failures.append(f"expected independently sampled {field} values")
        # A sample of full-width values has a 2**-128 chance of missing the high bit.
        if max(values) < 2**(width - 1):
            failures.append(f"expected {field} values to exercise all {width} bits")
    return failures


if __name__ == "__main__":
    failures = probe_new_message_id()
    for failure in failures:
        print(failure)
    raise SystemExit(bool(failures))
