# scenario: new_event_id
"""honest-observe generative law for new_event_id: the reader that pulls one fresh event id from the
random source -- a UUID v7, time-ordered so the log sorts by creation without a separate column
(.hd note; specs/features/honest-observe.feature, subject new_event_id).

The portable value map cannot express this: new_event_id reads the random source, so its output is
non-deterministic and no single literal fixes it. What IS fixed by the .hd "UUID v7, time-ordered"
note is the STRUCTURE of the returned id, and that structure is what this law pins by calling the
REAL new_event_id() (no mocks) and asserting UUID-v7 shape on its output:

  - the returned id parses as a UUID and its version nibble is exactly 7;
  - its variant bits are the RFC-4122 variant (0b10);
  - its first 48 bits are the Unix millisecond timestamp: it lies between a clock read taken just
    before the call and one taken just after (within a small slack window), which pins the
    ms-timestamp scaling constants;
  - ids generated in sequence across a millisecond gap are time-ordered: the later id's 48-bit
    timestamp field is >= the earlier id's, and the lexicographic order of the hex is non-decreasing.

These four assertions are the structural invariant the mutation gate's number_shift survivors on the
UUID-v7 bit-math (the ms-timestamp scaling, the rand-bit masks, the version nibble 0x7, the variant
bits 0x2, and the shift widths 10/12/80/76/64/62) must not be able to satisfy if mutated.
"""

import time
import uuid

from honest_observe.emit import new_event_id

# A small slack in milliseconds absorbing scheduling jitter between the clock read and the call,
# while staying far below the sleep gap (2 ms) used for the ordering case so ordering stays decisive.
_SLACK_MS = 2000


def _ms48(id_str):
    """The top 48 bits of the UUID: the field UUID v7 defines as the Unix millisecond timestamp."""
    return uuid.UUID(id_str).int >> 80


def probe_odd_millisecond():
    """An odd Unix millisecond must survive intact, even at the timestamp's lowest bit."""
    deadline = time.monotonic() + 1
    while time.monotonic() < deadline:
        before = time.time_ns() // 1_000_000
        event_id = new_event_id()
        after = time.time_ns() // 1_000_000
        # Discard calls that straddle a tick or a scheduling pause.
        if before == after and before % 2:
            observed = _ms48(event_id)
            if observed != before:
                return [f"UUID timestamp {observed} differs from observed odd millisecond {before}"]
            return []
        time.sleep(0.0001)
    return ["Could not observe a new_event_id call within one odd millisecond"]


def probe_new_event_id():
    """new_event_id() returns a fresh UUID v7 (version 7, RFC-4122 variant) whose first 48 bits are
    the Unix millisecond timestamp, time-ordered so ids generated later sort after earlier ones."""
    bad = []

    # --- version nibble and variant bits (one real call) ---
    before_ms = int(time.time() * 1000)
    id1 = new_event_id()
    after_ms = int(time.time() * 1000)

    try:
        u1 = uuid.UUID(id1)
    except (ValueError, AttributeError, TypeError) as exc:
        return [f"new_event_id() -> {id1!r}, does not parse as a UUID: {exc}"]

    if u1.version != 7:
        bad.append(f"new_event_id() -> {id1}, UUID version is {u1.version}, expected 7")

    if u1.variant != uuid.RFC_4122:
        bad.append(
            f"new_event_id() -> {id1}, UUID variant is {u1.variant!r}, "
            f"expected RFC_4122 ({uuid.RFC_4122!r})"
        )

    # --- first 48 bits are the Unix millisecond timestamp, within the clock window ---
    ts1 = _ms48(id1)
    low = before_ms - _SLACK_MS
    high = after_ms + _SLACK_MS
    if not (low <= ts1 <= high):
        bad.append(
            f"new_event_id() -> {id1}, top-48-bit field {ts1} not in clock window "
            f"[{low}, {high}] (before={before_ms}, after={after_ms})"
        )

    # --- time-ordering across a millisecond gap ---
    time.sleep(0.004)  # ~4 ms, comfortably more than one millisecond tick
    id2 = new_event_id()
    ts2 = _ms48(id2)

    if ts2 < ts1:
        bad.append(
            f"new_event_id() later id {id2} has 48-bit timestamp {ts2} < earlier id "
            f"{id1} timestamp {ts1}; ids are not time-ordered"
        )

    # lexicographic order of the 32-hex form: with the timestamp in the high bits, a later id
    # (generated after a millisecond gap) must not sort before an earlier one.
    if uuid.UUID(id2).hex < uuid.UUID(id1).hex:
        bad.append(
            f"new_event_id() later id hex {uuid.UUID(id2).hex} sorts before earlier id hex "
            f"{uuid.UUID(id1).hex}; string order is not time-ordered"
        )

    return bad


# The random-bit layout of UUID v7 (section 2.1, .hd note "reads random"): 12 random bits land at
# value bits 64..75 (rand_a) and 62 random bits land at value bits 0..61 (rand_b). The structural
# probe above pins the version nibble, variant bits, timestamp and ordering, but it never touches the
# random bits, so a mutation to the rand-bit math -- a wider or narrower mask, a mis-aligned shift, a
# placement that collides with the version/variant constants -- leaves a bit frozen (always 0 or always
# 1) without ever failing the four structural assertions. This probe pins that EVERY declared random
# bit position is genuinely random: across a large sample each must take both 0 and 1. A frozen bit is
# the number_shift mutant's fingerprint in the one region the structural probe cannot see.
_SAMPLE = 2000
_RAND_A_BITS = 12  # value bits 64..75
_RAND_B_BITS = 62  # value bits 0..61


def probe_new_event_id_bit_variation():
    """Across a large sample of real new_event_id() ids, every one of the 12 rand_a random bits and
    every one of the 62 rand_b random bits takes both value 0 and value 1 -- none is frozen -- so the
    UUID-v7 random-bit masks, shifts and placements carry live entropy at each declared position."""
    bad = []

    # Accumulate, per bit position, whether it was ever seen set and ever seen clear across the sample.
    a_seen_one = [False] * _RAND_A_BITS
    a_seen_zero = [False] * _RAND_A_BITS
    b_seen_one = [False] * _RAND_B_BITS
    b_seen_zero = [False] * _RAND_B_BITS
    boundary_pairs = set()

    for _ in range(_SAMPLE):
        value = uuid.UUID(new_event_id()).int
        rand_a = (value >> 64) & 0x0FFF
        rand_b = value & 0x3FFFFFFFFFFFFFFF
        # Both bits can vary individually even when the two fields reuse one random bit.
        boundary_pairs.add((rand_a >> 11, rand_b & 1))
        for pos in range(_RAND_A_BITS):
            if (rand_a >> pos) & 1:
                a_seen_one[pos] = True
            else:
                a_seen_zero[pos] = True
        for pos in range(_RAND_B_BITS):
            if (rand_b >> pos) & 1:
                b_seen_one[pos] = True
            else:
                b_seen_zero[pos] = True

    missing = {(0, 0), (0, 1), (1, 0), (1, 1)} - boundary_pairs
    if missing:
        bad.append(f"UUID rand_a high bit and rand_b low bit never produced {sorted(missing)} across {_SAMPLE} ids")

    for pos in range(_RAND_A_BITS):
        if not (a_seen_one[pos] and a_seen_zero[pos]):
            state = "always 1" if a_seen_one[pos] else "always 0"
            bad.append(
                f"new_event_id() rand_a bit {pos} (value bit {64 + pos}) is constant ({state}) "
                f"across {_SAMPLE} ids; that random bit carries no entropy"
            )
    for pos in range(_RAND_B_BITS):
        if not (b_seen_one[pos] and b_seen_zero[pos]):
            state = "always 1" if b_seen_one[pos] else "always 0"
            bad.append(
                f"new_event_id() rand_b bit {pos} (value bit {pos}) is constant ({state}) "
                f"across {_SAMPLE} ids; that random bit carries no entropy"
            )

    return bad
