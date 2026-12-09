# scenario: _hc_p020 accepts a read after a match whose False arm raises
# inherits: hd=python/honest-check/honest-check.hd::_hc_p020 -> feature=specs/features/honest-check.feature::_hc_p020 accepts a read after a match whose False arm raises

CASES = {
    'fixture_shape': ('TABLE = {"a": 1, "b": 2}\ndef _fault(code):\n    match code in TABLE:\n        case False:\n            raise ValueError(f"unknown fault code {code!r}; expected one of {sorted(TABLE)}")\n    return {"code": code, "advice": TABLE[code]}\n', 0),
    'guarded_miss_does_not_prove_membership': ('TABLE = {"a": 1, "b": 2}\ndef check(key, allowed):\n    match key in TABLE:\n        case False if allowed:\n            return\n    return TABLE[key]\n', 1),
    'wildcard_covers_the_unmatched_miss': ('TABLE = {"a": 1, "b": 2}\ndef check(key, allowed):\n    match key in TABLE:\n        case True:\n            pass\n        case _:\n            return\n    return TABLE[key]\n', 0),
    'negated_membership_true_arm_is_the_miss': ('TABLE = {"a": 1, "b": 2}\ndef check(key, allowed):\n    match key not in TABLE:\n        case True:\n            return\n        case _:\n            pass\n    return TABLE[key]\n', 0),
    'multiple_subjects_are_not_a_membership_test': ('TABLE = {"a": 1, "b": 2}\ndef check(key, allowed):\n    match key in TABLE, allowed:\n        case False, _:\n            return\n    return TABLE[key]\n', 1),
    'read_in_subject_keeps_prior_proof': ('TABLE = {"a": 1, "b": 2}\ndef check(key, allowed):\n    if key not in TABLE:\n        return\n    match TABLE[key]:\n        case _:\n            return\n', 0),
    'read_in_guard_keeps_prior_proof': ('TABLE = {"a": 1, "b": 2}\ndef check(key, allowed):\n    if key not in TABLE:\n        return\n    match allowed:\n        case _ if TABLE[key]:\n            return\n', 0),
    'effect_in_subject_invalidates_proof': ('TABLE = {"a": 1, "b": 2}\ndef check(key, allowed):\n    if key not in TABLE:\n        return\n    match allowed():\n        case _:\n            return TABLE[key]\n', 1),
    'unconditional_wildcard_ends_the_miss_path': ('TABLE = {"a": 1, "b": 2}\ndef check(key, allowed):\n    if key not in TABLE:\n        match allowed:\n            case _:\n                return\n    return TABLE[key]\n', 0),
    'guarded_wildcard_can_leave_the_miss_path': ('TABLE = {"a": 1, "b": 2}\ndef check(key, allowed):\n    if key not in TABLE:\n        match allowed:\n            case _ if allowed:\n                return\n    return TABLE[key]\n', 1),
    'literal_is_not_a_wildcard': ('TABLE = {"a": 1, "b": 2}\ndef check(key, allowed):\n    if key not in TABLE:\n        match allowed:\n            case 0:\n                return\n    return TABLE[key]\n', 1),
    'wildcard_keeps_the_remaining_member_path': ('TABLE = {"a": 1, "b": 2}\ndef check(key):\n    match key in TABLE:\n        case False:\n            return\n        case _:\n            return TABLE[key]\n', 0),
    'comment_does_not_change_the_membership_subject': ('TABLE = {"a": 1, "b": 2}\ndef check(key):\n    match key in TABLE:  # a comment is not a subject\n        case False:\n            return\n    return TABLE[key]\n', 0),
    'effect_after_the_arm_read_does_not_invalidate_its_proof': ('TABLE = {"a": 1, "b": 2}\ndef check(key, action):\n    if key not in TABLE:\n        return\n    match action:\n        case _:\n            value = TABLE[key]\n            action()\n            return value\n', 0),
}


def probe_hc_p020_match_false_raises():
    from honest_check import build_context
    from honest_check.rules import _hc_p020

    bad = []
    for case, (source, expected) in CASES.items():
        found = len(_hc_p020(build_context(source.encode(), "case.py", {})))
        bad += [] if found == expected else [f"{case}: {found} findings, expected {expected}"]
    return bad
