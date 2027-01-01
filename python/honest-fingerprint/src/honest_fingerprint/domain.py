import hashlib
import json
from honest_type import is_fault


def _no_match_hash_algo(algo: str) -> dict:
    return {
        'code': 'hash_algo_invalid',
        'message': f"compute_fingerprint: expected sha256 or sha512, received {algo!r}",
    }

def _no_match_visit_outcome(outcome: str) -> dict:
    return {
        'code': 'visit_outcome_invalid',
        'message': f"record_visit_entry: expected success, denied, or expired, received {outcome!r}",
    }

def canonicalize_record(payload: dict, required_keys: list[str]) -> dict:
    checks = (
        (not payload, lambda: {'code': 'payload_empty', 'message': 'canonicalize_record: payload must be non-empty'}),
        (any(map(lambda k: k not in payload or payload[k] is None, required_keys)), lambda: {'code': 'missing_required_key', 'message': f"canonicalize_record: missing required keys {sorted(filter(lambda k: k not in payload or payload[k] is None, required_keys))!r}"}),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: {
            'canonical_json': json.dumps(payload, sort_keys=True, separators=(',', ':')),
            'field_count': len(payload),
        },
    }[failed is not None]()

def compute_fingerprint(payload: dict, required_keys: list[str], algo: str) -> dict:
    ALGOS = {'sha256': hashlib.sha256, 'sha512': hashlib.sha512}
    algo_checked = algo in ALGOS
    canon = canonicalize_record(payload, required_keys)
    return {
        True: lambda: _no_match_hash_algo(algo),
        False: lambda: {
            True: lambda: canon,
            False: lambda: {
                'algo': algo,
                'digest': ALGOS[algo](canon['canonical_json'].encode('utf-8')).hexdigest(),
                'field_count': canon['field_count'],
            },
        }[is_fault(canon)](),
    }[not algo_checked]()

def verify_fingerprint(payload: dict, required_keys: list[str], expected_digest: str, algo: str) -> dict:
    computed = compute_fingerprint(payload, required_keys, algo)
    return {
        True: lambda: computed,
        False: lambda: {
            True: lambda: {'verified': True, 'algo': algo, 'digest': computed['digest']},
            False: lambda: {'code': 'fingerprint_mismatch', 'message': f"verify_fingerprint: expected {expected_digest!r}, received {computed['digest']!r}"},
        }[computed['digest'] == expected_digest](),
    }[is_fault(computed)]()

def record_visit_entry(ledger: list[dict], event: dict) -> dict:
    actor_id = str(event.get('actor_id') or '').strip()
    timestamp_utc = str(event.get('timestamp_utc') or '').strip()
    outcome = str(event.get('outcome') or '')
    outcome_checked = outcome in ('success', 'denied', 'expired')
    checks = (
        (not actor_id, lambda: {'code': 'actor_missing', 'message': 'record_visit_entry: actor_id must be non-empty'}),
        (not timestamp_utc, lambda: {'code': 'timestamp_missing', 'message': 'record_visit_entry: timestamp_utc must be non-empty'}),
        (not outcome_checked, lambda: _no_match_visit_outcome(outcome)),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: {
            'count': len((lambda ledger: ledger + [{'actor_id': actor_id, 'timestamp_utc': timestamp_utc, 'outcome': outcome}])(list(ledger))),
            'entries': (lambda ledger: ledger + [{'actor_id': actor_id, 'timestamp_utc': timestamp_utc, 'outcome': outcome}])(list(ledger)),
        },
    }[failed is not None]()
