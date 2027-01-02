import hashlib
import json
import math
import re
from collections.abc import Mapping, Sequence
from honest_type import is_fault

hash_algos = frozenset(('sha256', 'sha512'))
visit_outcomes = frozenset(('success', 'denied', 'expired'))

_is_mapping = lambda value: isinstance(value, Mapping)
_is_str = lambda value: isinstance(value, str)
_is_nonempty_str = lambda value: isinstance(value, str) and len(value.strip()) > 0
_is_bool = lambda value: isinstance(value, bool)
_is_int = lambda value: isinstance(value, int) and not isinstance(value, bool)
_is_number = lambda value: isinstance(value, (int, float)) and not isinstance(value, bool)
_is_list_like = lambda value: isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray))

def _fault(code: str, message: str) -> dict:
    return {"is_err": True, "code": code, "message": message}

def _no_match_hash_algo(algo: any) -> dict:
    return _fault("hash_algo_invalid", f"compute_fingerprint: expected algo in {sorted(hash_algos)!r}, received {algo!r}")

def _no_match_visit_outcome(outcome: any) -> dict:
    return _fault("visit_outcome_invalid", f"record_visit_entry: expected outcome in {sorted(visit_outcomes)!r}, received {outcome!r}")

def _is_json_safe(value: any) -> bool:
    return (
        value is None or _is_bool(value) or _is_int(value) or _is_str(value)
    ) or (
        _is_number(value) and math.isfinite(value)
    ) or (
        _is_list_like(value) and all(map(_is_json_safe, value))
    ) or (
        _is_mapping(value) and all(map(lambda kv: _is_str(kv[0]) and _is_json_safe(kv[1]), value.items()))
    )

def canonicalize_record(payload: any, required_keys: any) -> dict:
    checks = (
        (not _is_mapping(payload) or len(payload) <= 0, lambda: _fault("payload_empty", "canonicalize_record: expected non-empty mapping payload")),
        (is_fault(payload), lambda: payload),
        (not _is_list_like(required_keys) or not all(map(_is_str, required_keys)), lambda: _fault("required_keys_invalid", "canonicalize_record: expected list-like required_keys of str")),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: {
            True: lambda: _fault("missing_required_key", f"canonicalize_record: expected {sorted(required_keys)!r}, received {sorted(payload.keys())!r}"),
            False: lambda: {
                True: lambda: _fault("payload_value_invalid", "canonicalize_record: payload contains NaN/Inf or non-JSON-serializable value"),
                False: lambda: {"canonical_json": json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False), "field_count": len(payload)},
            }[_is_json_safe(payload) is False](),
        }[bool(missing := sorted(filter(lambda k: k not in payload or payload[k] is None, required_keys)))](),
    }[failed is not None]()

def compute_fingerprint(payload: any, required_keys: any, algo: any) -> dict:
    ALGOS = {"sha256": hashlib.sha256, "sha512": hashlib.sha512}
    checks = (
        (not _is_str(algo) or algo not in ALGOS, lambda: _no_match_hash_algo(algo)),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: (lambda canon: {
            True: lambda: canon,
            False: lambda: {"algo": algo, "digest": ALGOS[algo](canon["canonical_json"].encode("utf-8")).hexdigest(), "field_count": canon["field_count"]},
        }[is_fault(canon)]())(canonicalize_record(payload, required_keys)),
    }[failed is not None]()

def verify_fingerprint(payload: any, required_keys: any, expected_digest: any, algo: any) -> dict:
    txt = {True: lambda: expected_digest.strip(), False: lambda: ''}[_is_str(expected_digest)]()
    computed = compute_fingerprint(payload, required_keys, algo)
    checks = (
        (not _is_nonempty_str(txt), lambda: _fault("digest_invalid", "verify_fingerprint: expected non-empty str expected_digest")),
        (is_fault(computed), lambda: computed),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: {
            True: lambda: {"verified": True, "algo": algo, "digest": computed["digest"]},
            False: lambda: _fault("fingerprint_mismatch", f"verify_fingerprint: expected {txt!r}, received {computed['digest']!r}"),
        }[computed["digest"] == txt](),
    }[failed is not None]()

def _is_utc_timestamp(ts: any) -> bool:
    txt = {True: lambda: ts.strip(), False: lambda: ''}[_is_str(ts)]()
    return _is_nonempty_str(txt) and bool(re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z$", txt))

def record_visit_entry(ledger: any, event: any) -> dict:
    ev = {True: lambda: event, False: lambda: {}}[_is_mapping(event)]()
    actor = ev.get("actor_id")
    ts = ev.get("timestamp_utc")
    out = ev.get("outcome")
    checks = (
        (not _is_list_like(ledger), lambda: _fault("ledger_invalid", "record_visit_entry: expected list-like ledger")),
        (_is_mapping(event) and is_fault(event), lambda: event),
        (not _is_mapping(event), lambda: _fault("event_invalid", "record_visit_entry: expected mapping event")),
        (not _is_nonempty_str(actor), lambda: _fault("actor_missing", "record_visit_entry: expected non-empty str actor_id")),
        (not _is_utc_timestamp(ts), lambda: _fault("timestamp_invalid", "record_visit_entry: expected ISO-8601 UTC timestamp_utc")),
        (not _is_str(out) or out not in visit_outcomes, lambda: _no_match_visit_outcome(out)),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: (lambda entries: {"count": len(entries), "entries": entries})(list(ledger) + [{"actor_id": actor.strip(), "timestamp_utc": ts.strip(), "outcome": out}]),
    }[failed is not None]()
