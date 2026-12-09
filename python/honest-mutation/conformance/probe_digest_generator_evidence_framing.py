# scenario: digest_generator_evidence length-prefixes present values and marks absent ones
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::digest_generator_evidence -> feature=specs/features/honest-mutation.feature::digest_generator_evidence length-prefixes present values and marks absent ones -> test=python/honest-mutation/conformance/probe_digest_generator_evidence_framing.py::probe_digest_generator_evidence_framing
"""digest_generator_evidence length-prefixes present values and marks absent ones."""

import hashlib

from honest_mutation.report import digest_generator_evidence


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def probe_digest_generator_evidence_framing():
    bad = []
    change = {"unit": "u", "change_kind": "k", "span": None, "location": None, "original": "", "replacement": "x", "label": "l", "observation": "survived", "cause": None}
    one, zero = (1).to_bytes(8, "big"), bytes(8)
    expected = hashlib.sha256(b"\x01" + one + b"k" + b"\x00" + b"\x01" + zero + b"\x01" + one + b"x").hexdigest()
    check(bad, "absent location", digest_generator_evidence(change), expected)
    empty = hashlib.sha256(b"\x01" + one + b"k" + b"\x01" + zero + b"\x01" + zero + b"\x01" + one + b"x").hexdigest()
    check(bad, "empty location", digest_generator_evidence({**change, "location": ""}), empty)
    two = (2).to_bytes(8, "big")
    wide = hashlib.sha256(b"\x01" + one + b"k" + b"\x00" + b"\x01" + zero + b"\x01" + two + "\u00e9".encode()).hexdigest()
    check(bad, "byte length", digest_generator_evidence({**change, "replacement": "\u00e9"}), wide)
    return bad
