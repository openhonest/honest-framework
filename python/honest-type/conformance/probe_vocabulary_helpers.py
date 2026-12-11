# scenario: _reserved_fault reports the reserved member and its layer
# inherits: hd=python/honest-type/honest-type.hd::_reserved_fault -> feature=specs/features/honest-type.feature::_reserved_fault reports the reserved member and its layer
# scenario: _overlap_fault reports the exact shared members
# inherits: hd=python/honest-type/honest-type.hd::_overlap_fault -> feature=specs/features/honest-type.feature::_overlap_fault reports the exact shared members
# scenario: _accept_count counts accepted sample positions
# inherits: hd=python/honest-type/honest-type.hd::_accept_count -> feature=specs/features/honest-type.feature::_accept_count counts accepted sample positions
# scenario: _catch_all_fault reports the name and corpus counts
# inherits: hd=python/honest-type/honest-type.hd::_catch_all_fault -> feature=specs/features/honest-type.feature::_catch_all_fault reports the name and corpus counts
# scenario: _requires_faults reports each unknown required base in order
# inherits: hd=python/honest-type/honest-type.hd::_requires_faults -> feature=specs/features/honest-type.feature::_requires_faults reports each unknown required base in order
# scenario: _capture_faults checks the base named by the capture
# inherits: hd=python/honest-type/honest-type.hd::_capture_faults -> feature=specs/features/honest-type.feature::_capture_faults checks the base named by the capture
# scenario: _requires_subset compares required name and value pairs in both directions
# inherits: hd=python/honest-type/honest-type.hd::_requires_subset -> feature=specs/features/honest-type.feature::_requires_subset compares required name and value pairs in both directions
# scenario: _ambiguous_fault names the two conflicting compositions
# inherits: hd=python/honest-type/honest-type.hd::_ambiguous_fault -> feature=specs/features/honest-type.feature::_ambiguous_fault names the two conflicting compositions
# scenario: _build_vocabulary normalizes and validates nonempty declarations
# inherits: hd=python/honest-type/honest-type.hd::_build_vocabulary -> feature=specs/features/honest-type.feature::_build_vocabulary normalizes and validates nonempty declarations
# scenario: _merge_checked validates the combined vocabulary
# inherits: hd=python/honest-type/honest-type.hd::_merge_checked -> feature=specs/features/honest-type.feature::_merge_checked validates the combined vocabulary
"""Exact construction and merge witnesses for the vocabulary helper group."""

from importlib import import_module

from honest_type import composed, maybe, predicate

vocabulary = import_module("honest_type.vocabulary")

# A fixed predicate just below the catch-all rejection arm. It accepts all other tokens.
_DECLINED_AT_THRESHOLD = frozenset({
    '\tqG', '\tqGX', '\tqGX/*kAR8{', '',
    'EV', '9}f', 'ctJ0', 'GX/*k',
    ',>hyO5', 'evL2?—p', 'IZ#ümCT.', '_+j Q7]du',
    'gxN4(arHY@', 'K1!λoEV-=iz', "@élBS9}fwM3'", 'izP6[ctJ0:ñnD',
    "M3'\tqGX/*kAR8{", ':ñnDU,>hyO5)bsI', 'kAR8{evL2?—pFW_+', 'O',
    '?—', 'mCT', 'Q7]d', '(arHY',
    'oEV-=i', 'S9}fwM3', '[ctJ0:ñn', 'qGX/*kAR8',
    'U,>hyO5)bs', '{evL2?—pFW_', 'sIZ#ümCT.<gx', 'W_+j Q7]duK1!',
    '<gxN4(arHY@élB', 'uK1!λoEV-=izP6[', "Y@élBS9}fwM3'\tqG", '=',
    'wM', '0:ñ', '*kAR', 'yO5)b',
    '2?—pFW', 'ümCT.<g', ' Q7]duK1', '4(arHY@él',
    'λoEV-=izP6', "BS9}fwM3'\tq", '6[ctJ0:ñnDU,', '\tqGX/*kAR8{ev',
    'DU,>hyO5)bsIZ#', '8{evL2?—pFW_+j ',
})


def _fault_fields(found, code, detail):
    return (found["is_err"], found["code"], found["category"], found["results"], found["detail"]) == (
        True, code, "server", [], detail,
    )


def probe_vocabulary_helpers():
    found = vocabulary._reserved_fault("if")
    assert _fault_fields(found, "reserved_word_in_vocabulary", {"word": "if", "layer": "cross-language"}), found
    found = vocabulary._overlap_fault((("left", {"z", "x", "only-left"}), ("right", {"x", "z"})))
    assert _fault_fields(found, "vocabulary_overlap", {"type_a": "left", "type_b": "right", "shared": ["x", "z"]}), found

    def hit_empty_throw_otherwise(token):
        if token:
            raise ValueError("not accepted")
        return True

    assert vocabulary._accept_count(predicate(hit_empty_throw_otherwise)) == 1
    assert vocabulary._accept_count(predicate(lambda _: True)) == 1000
    found = vocabulary._catch_all_fault("accepts", 999)
    assert _fault_fields(found, "catch_all_recognizer", {"type": "accepts", "accepted": 999, "sampled": 1000}), found

    candidate = composed("combo", {"missing": "v", "mark": "m", "another": "a"}, maybe("captured"))
    invalid_requires = vocabulary._requires_faults(candidate, {"mark", "captured"})
    assert [f["detail"] for f in invalid_requires] == [
        {"composed": "combo", "unknown_base": "missing"}, {"composed": "combo", "unknown_base": "another"},
    ], invalid_requires
    assert all(f["code"] == "unknown_composed_base" and f["category"] == "server" for f in invalid_requires)
    assert vocabulary._requires_faults(candidate, {"missing", "mark", "another"}) == []
    found, = vocabulary._capture_faults(candidate, {"mark"})
    assert _fault_fields(found, "unknown_composed_base", {"composed": "combo", "unknown_base": "captured"}), found
    assert vocabulary._capture_faults(candidate, {"captured"}) == []

    subset = composed("subset", {"mark": "m"}, "mark")
    superset = composed("superset", {"mark": "m", "another": "a"}, "mark")
    different = composed("different", {"mark": "other"}, "mark")
    assert vocabulary._requires_subset(subset, superset) and vocabulary._requires_subset(superset, subset)
    assert not vocabulary._requires_subset(subset, different)
    found = vocabulary._ambiguous_fault((superset, subset))
    assert _fault_fields(found, "ambiguous_capture", {"composed_a": "superset", "composed_b": "subset"}), found

    first = vocabulary._build_vocabulary({"a": {"if", "shared-value"}, "b": {"shared-value"}}, [candidate])
    assert first["code"] == "reserved_word_in_vocabulary", first
    left = vocabulary._build_vocabulary({"a": {"first-value"}}, None)
    assert left == {"base_types": {"a": {"kind": "set", "members": frozenset({"first-value"})}}, "composed_types": []}, left
    left_comp = composed("left_combo", {"a": "first-value"}, "a")
    right_comp = composed("right_combo", {"b": "second-value"}, "b")
    left_with_comp = vocabulary._build_vocabulary({"a": {"first-value"}}, [left_comp])
    right = vocabulary._build_vocabulary({"b": {"second-value"}}, [right_comp])
    assert left_with_comp == {**left, "composed_types": [left_comp]}, left_with_comp
    assert vocabulary._merge_checked(left_with_comp, right) == {
        "base_types": {**left["base_types"], **right["base_types"]}, "composed_types": [left_comp, right_comp],
    }
    overlapping = vocabulary._build_vocabulary({"c": {"first-value"}}, None)
    found = vocabulary._merge_checked(left, overlapping)
    assert _fault_fields(found, "vocabulary_overlap", {"type_a": "a", "type_b": "c", "shared": ["first-value"]}), found
    empty = vocabulary.vocabulary({})
    assert _fault_fields(empty, "empty_vocabulary", {}), empty
    collision = vocabulary.merge(left, left_with_comp)
    assert _fault_fields(collision, "vocabulary_name_collision", {"shared_names": ["a"]}), collision

    sample = vocabulary._CATCH_ALL_SAMPLE
    omitted = frozenset(sample[:50])
    assert vocabulary._check_catch_all({"limit": predicate(lambda token: token not in omitted)}) == []
    above = frozenset(sample[:49])
    found, = vocabulary._check_catch_all({"above": predicate(lambda token: token not in above)})
    assert _fault_fields(found, "catch_all_recognizer", {"type": "above", "accepted": 951, "sampled": 1000}), found

    stable = vocabulary.vocabulary({"fixed": predicate(lambda token: token not in _DECLINED_AT_THRESHOLD)})
    assert set(stable) == {"base_types", "composed_types"}, stable

    same_requires = composed("same", {"mark": "m"}, "mark")
    assert vocabulary._requires_subset(subset, same_requires)
    assert vocabulary._requires_subset(same_requires, subset)
    return []
