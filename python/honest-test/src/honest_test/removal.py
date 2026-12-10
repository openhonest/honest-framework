# Architecture: python/honest-test/honest-test-removal.hd (section 9.6, line-removed mutation).
import hashlib
from itertools import compress

from honest_test._util import _pick

_refusal = lambda reason, detail: {"reason": reason, "detail": detail}

_stale_digest = lambda ev, computed, length: _refusal("stale_digest", f"source digest {computed} does not match evidence digest {ev['source_digest']}")
_invalid_range = lambda ev, computed, length: _refusal("invalid_range", f"byte range {ev['start_byte']}..{ev['end_byte']} does not address a source of {length} bytes")
_stale_text = lambda ev, computed, length: _refusal("stale_text", f"source bytes {ev['start_byte']}..{ev['end_byte']} do not match the evidence text")
_documentation_pending = lambda ev, computed, length: _refusal("documentation_policy_pending", "documentation removal awaits scoped deletion evidence")
_unsupported_site = lambda ev, computed, length: _refusal("unsupported_site", "semicolon-delimited statement is not removable")
_ambiguous_site = lambda ev, computed, length: _refusal("ambiguous_site", "evidence does not resolve to one statement or one if-statement arm")

_plan = lambda ev, replacement: {"start_byte": ev["start_byte"], "end_byte": ev["end_byte"], "original": ev["text"], "replacement": replacement}

# The site kind decides the edit or the refusal; each row takes (evidence, computed digest, source length).
_SITE_ROWS = {
    "statement_with_siblings": lambda ev, computed, length: _plan(ev, ""),
    "sole_statement": lambda ev, computed, length: _plan(ev, "pass"),
    "alternative_arm": lambda ev, computed, length: _plan(ev, ""),
    "documentation": lambda ev, computed, length: _documentation_pending(ev, computed, length),
    "unsupported": lambda ev, computed, length: _unsupported_site(ev, computed, length),
}

# Rows match by equality, never by hash, so an unhashable site value reaches the catch-all row like any other unknown value.
_site_row = lambda site: (list(compress(_SITE_ROWS.values(), (word == site for word in _SITE_ROWS))) + [_ambiguous_site])[0]

# An offset inside the source on a UTF-8 continuation byte (10xxxxxx) splits a character; the source length is a valid end.
_splits_character = lambda source, offset: offset < len(source) and (source[offset] & 0xC0) == 0x80

# Short-circuit order keeps every index inside the source: the bounds are tested before the bytes are read.
_range_invalid = lambda source, ev: (
    ev["start_byte"] < 0
    or ev["end_byte"] > len(source)
    or ev["start_byte"] >= ev["end_byte"]
    or _splits_character(source, ev["start_byte"])
    or _splits_character(source, ev["end_byte"])
)

_text_stale = lambda source, ev: source[ev["start_byte"]:ev["end_byte"]] != ev["text"].encode("utf-8")


# inherits: hd=python/honest-test/honest-test-removal.hd::digest_source -> feature=specs/features/honest-test.feature::digest_source returns the declared digest of the empty source -> test=python/honest-test/conformance/probe_digest_source_empty.py::probe_digest_source_empty
# inherits: hd=python/honest-test/honest-test-removal.hd::digest_source -> feature=specs/features/honest-test.feature::digest_source returns the same lowercase digest for the same bytes -> test=python/honest-test/conformance/probe_digest_source_repeatable.py::probe_digest_source_repeatable
# inherits: hd=python/honest-test/honest-test-removal.hd::digest_source -> feature=specs/features/honest-test.feature::digest_source computes the SHA-256 digest that scopes parser evidence -> test=python/honest-test/conformance/probe_digest_source_sha256.py::probe_digest_source_sha256
# hd: digest_source
def digest_source(source):
    return hashlib.sha256(source).hexdigest()

# inherits: hd=python/honest-test/honest-test-removal.hd::splice_removal -> feature=specs/features/honest-test.feature::splice_removal applies one verified plan and preserves every byte outside the span -> test=python/honest-test/conformance/probe_splice_removal_preserves.py::probe_splice_removal_preserves
# inherits: hd=python/honest-test/honest-test-removal.hd::splice_removal -> feature=specs/features/honest-test.feature::splice_removal deletes a sibling statement or alternative arm and keeps the surrounding whitespace -> test=python/honest-test/conformance/probe_splice_removal_siblings_arms.py::probe_splice_removal_siblings_arms
# inherits: hd=python/honest-test/honest-test-removal.hd::splice_removal -> feature=specs/features/honest-test.feature::splice_removal leaves pass at a sole statement's own position and indentation -> test=python/honest-test/conformance/probe_splice_removal_sole.py::probe_splice_removal_sole
# hd: splice_removal
def splice_removal(source, plan):
    return {
        "source": source[:plan["start_byte"]] + plan["replacement"].encode("utf-8") + source[plan["end_byte"]:],
        **plan,
    }

# inherits: hd=python/honest-test/honest-test-removal.hd::plan_removal -> feature=specs/features/honest-test.feature::plan_removal names the earliest failing integrity check when several fail -> test=python/honest-test/conformance/probe_plan_removal_earliest_failure.py::probe_plan_removal_earliest_failure
# inherits: hd=python/honest-test/honest-test-removal.hd::plan_removal -> feature=specs/features/honest-test.feature::plan_removal refuses failed integrity before the documentation policy -> test=python/honest-test/conformance/probe_plan_removal_integrity_before_documentation.py::probe_plan_removal_integrity_before_documentation
# inherits: hd=python/honest-test/honest-test-removal.hd::plan_removal -> feature=specs/features/honest-test.feature::plan_removal refuses failed integrity before the unknown-site catch-all -> test=python/honest-test/conformance/probe_plan_removal_integrity_before_unknown_site.py::probe_plan_removal_integrity_before_unknown_site
# inherits: hd=python/honest-test/honest-test-removal.hd::plan_removal -> feature=specs/features/honest-test.feature::plan_removal refuses failed integrity before an unsupported or unresolved site -> test=python/honest-test/conformance/probe_plan_removal_integrity_before_unsupported_unresolved.py::probe_plan_removal_integrity_before_unsupported_unresolved
# inherits: hd=python/honest-test/honest-test-removal.hd::plan_removal -> feature=specs/features/honest-test.feature::plan_removal refuses a byte range that cannot address the source -> test=python/honest-test/conformance/probe_plan_removal_invalid_range.py::probe_plan_removal_invalid_range
# inherits: hd=python/honest-test/honest-test-removal.hd::plan_removal -> feature=specs/features/honest-test.feature::plan_removal refuses verified evidence for each non-removable site kind -> test=python/honest-test/conformance/probe_plan_removal_non_removable.py::probe_plan_removal_non_removable
# inherits: hd=python/honest-test/honest-test-removal.hd::plan_removal -> feature=specs/features/honest-test.feature::plan_removal verifies the evidence in fixed priority and decides the edit or the refusal -> test=python/honest-test/conformance/probe_plan_removal_priority.py::probe_plan_removal_priority
# inherits: hd=python/honest-test/honest-test-removal.hd::plan_removal -> feature=specs/features/honest-test.feature::plan_removal plans the replacement for each removable site kind -> test=python/honest-test/conformance/probe_plan_removal_site_kinds.py::probe_plan_removal_site_kinds
# inherits: hd=python/honest-test/honest-test-removal.hd::plan_removal -> feature=specs/features/honest-test.feature::plan_removal refuses a stale source digest with its exact detail -> test=python/honest-test/conformance/probe_plan_removal_stale_digest.py::probe_plan_removal_stale_digest
# inherits: hd=python/honest-test/honest-test-removal.hd::plan_removal -> feature=specs/features/honest-test.feature::plan_removal refuses evidence text that differs from the source span -> test=python/honest-test/conformance/probe_plan_removal_stale_text.py::probe_plan_removal_stale_text
# inherits: hd=python/honest-test/honest-test-removal.hd::plan_removal -> feature=specs/features/honest-test.feature::plan_removal trusts the parser-attested site kind without re-parsing -> test=python/honest-test/conformance/probe_plan_removal_trusts_site_kind.py::probe_plan_removal_trusts_site_kind
# inherits: hd=python/honest-test/honest-test-removal.hd::plan_removal -> feature=specs/features/honest-test.feature::plan_removal refuses an unknown site value as ambiguous_site when the integrity checks pass -> test=python/honest-test/conformance/probe_plan_removal_unknown_site.py::probe_plan_removal_unknown_site
# inherits: hd=python/honest-test/honest-test-removal.hd::plan_removal -> feature=specs/features/honest-test.feature::plan_removal treats an uppercase hex digest as stale -> test=python/honest-test/conformance/probe_plan_removal_uppercase_digest.py::probe_plan_removal_uppercase_digest
# hd: plan_removal
def plan_removal(source, evidence):
    computed = digest_source(source)
    length = len(source)
    return _pick(
        computed != evidence["source_digest"],
        lambda: _stale_digest(evidence, computed, length),
        lambda: _pick(
            _range_invalid(source, evidence),
            lambda: _invalid_range(evidence, computed, length),
            lambda: _pick(
                _text_stale(source, evidence),
                lambda: _stale_text(evidence, computed, length),
                lambda: _site_row(evidence["site"])(evidence, computed, length),
            ),
        ),
    )

# inherits: hd=python/honest-test/honest-test-removal.hd::remove_executable -> feature=specs/features/honest-test.feature::remove_executable removes one verified executable site or returns the refusal -> test=python/honest-test/conformance/probe_remove_executable_delegates.py::probe_remove_executable_delegates
# inherits: hd=python/honest-test/honest-test-removal.hd::remove_executable -> feature=specs/features/honest-test.feature::remove_executable refuses verified documentation evidence under the documentation policy -> test=python/honest-test/conformance/probe_remove_executable_documentation.py::probe_remove_executable_documentation
# inherits: hd=python/honest-test/honest-test-removal.hd::remove_executable -> feature=specs/features/honest-test.feature::remove_executable returns plan_removal's refusal unchanged and edits nothing -> test=python/honest-test/conformance/probe_remove_executable_returns_refusal_unchanged.py::probe_remove_executable_returns_refusal_unchanged
# inherits: hd=python/honest-test/honest-test-removal.hd::remove_executable -> feature=specs/features/honest-test.feature::remove_executable splices each parser-attested removable site kind -> test=python/honest-test/conformance/probe_remove_executable_splices_site_kinds.py::probe_remove_executable_splices_site_kinds
# inherits: hd=python/honest-test/honest-test-removal.hd::remove_executable -> feature=specs/features/honest-test.feature::remove_executable trusts the attested site kind and does not check that the edit parses -> test=python/honest-test/conformance/probe_remove_executable_trusts_site_kind.py::probe_remove_executable_trusts_site_kind
# hd: remove_executable
def remove_executable(source, evidence):
    plan = plan_removal(source, evidence)
    return _pick("reason" in plan, lambda: plan, lambda: splice_removal(source, plan))
