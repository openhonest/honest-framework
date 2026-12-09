# scenario: _hc_p020 rejects a read after the proof is invalidated
# inherits: hd=python/honest-check/honest-check.hd::_hc_p020 -> feature=specs/features/honest-check.feature::_hc_p020 rejects a read after the proof is invalidated

CASES = {
    'as_alias_rebinds': ('TABLE = {"a": 1, "b": 2}\ndef f(key, context=None):\n    if key not in TABLE:\n        return None\n    with context as key:\n        pass\n    return TABLE[key]\n', 1),
    'key_rebound': ('TABLE = {"a": 1, "b": 2}\ndef f(key, other):\n    if key not in TABLE:\n        return None\n    key = other\n    return TABLE[key]\n', 1),
    'table_rebound': ('TABLE = {"a": 1, "b": 2}\ndef f(key):\n    global TABLE\n    if key not in TABLE:\n        return None\n    TABLE = {}\n    return TABLE[key]\n', 1),
    'entry_deleted': ('TABLE = {"a": 1, "b": 2}\ndef f(key):\n    if key not in TABLE:\n        return None\n    del TABLE["a"]\n    return TABLE[key]\n', 1),
    'table_method': ('TABLE = {"a": 1, "b": 2}\ndef f(key):\n    if key not in TABLE:\n        return None\n    TABLE.clear()\n    return TABLE[key]\n', 1),
    'other_call': ('TABLE = {"a": 1, "b": 2}\ndef f(key, effect):\n    if key not in TABLE:\n        return None\n    effect()\n    return TABLE[key]\n', 1),
    'loop_rebinds': ('TABLE = {"a": 1, "b": 2}\ndef f(key, others):\n    if key not in TABLE:\n        return None\n    for other in others:\n        value = TABLE[key]\n        key = other\n    return value\n', 1),
}


# Paths that cross a statement with runtime effects, or enter a distinct Python scope.
_COMPLEX = {
    "try_body_keeps_proof": ("    if key not in TABLE:\n        return\n    try:\n        return TABLE[key]\n    except ValueError:\n        return None\n", 0),
    "except_cannot_assume_proof": ("    if key not in TABLE:\n        return\n    try:\n        effect()\n    except ValueError:\n        return TABLE[key]\n", 1),
    "after_try_cannot_assume_proof": ("    if key not in TABLE:\n        return\n    try:\n        pass\n    finally:\n        pass\n    return TABLE[key]\n", 1),
    "else_preserves_member_arm": ("    if key not in TABLE:\n        return\n    else:\n        return TABLE[key]\n", 0),
    "elif_checks_membership": ("    if effect:\n        return\n    elif key not in TABLE:\n        return\n    return TABLE[key]\n", 0),
    "function_definition_rebinds_key": ("    if key not in TABLE:\n        return\n    def key():\n        return 1\n    return TABLE[key]\n", 1),
    "function_definition_body_runs_later": ("    if key not in TABLE:\n        return\n    def nested():\n        effect()\n    return TABLE[key]\n", 0),
    "augmented_assignment_changes_key": ("    if key not in TABLE:\n        return\n    key += other\n    return TABLE[key]\n", 1),
    "class_statement_can_run_code": ("    if key not in TABLE:\n        return\n    class Example:\n        pass\n    return TABLE[key]\n", 1),
    "import_can_run_code": ("    if key not in TABLE:\n        return\n    import demo\n    return TABLE[key]\n", 1),
    "from_import_can_run_code": ("    if key not in TABLE:\n        return\n    from demo import anything\n    return TABLE[key]\n", 1),
    "yield_resumes_with_unknown_state": ("    if key not in TABLE:\n        return\n    yield None\n    return TABLE[key]\n", 1),
    "decorator_can_run_code": ("    if key not in TABLE:\n        return\n    @effect\n    def nested():\n        pass\n    return TABLE[key]\n", 1),
    "list_comprehension_has_own_scope": ("    if key not in TABLE:\n        return\n    return [TABLE[key] for item in other]\n", 1),
    "set_comprehension_has_own_scope": ("    if key not in TABLE:\n        return\n    return {TABLE[key] for item in other}\n", 1),
    "dict_comprehension_has_own_scope": ("    if key not in TABLE:\n        return\n    return {item: TABLE[key] for item in other}\n", 1),
    "generator_has_own_scope": ("    if key not in TABLE:\n        return\n    return (TABLE[key] for item in other)\n", 1),
    "lambda_has_own_scope": ("    if key not in TABLE:\n        return\n    return lambda: TABLE[key]\n", 1),
    'pattern_capture_changes_key': ('    if key not in TABLE:\n        return\n    match other:\n        case key:\n            return TABLE[key]\n', 1),
    'guarded_wildcard_has_a_fallthrough_path': ('    match other:\n        case _ if effect:\n            return\n    return TABLE[key]\n', 1),
    'while_body_has_no_entry_proof': ('    if key not in TABLE:\n        return\n    while effect:\n        return TABLE[key]\n', 1),
    'try_else_has_no_entry_proof': ('    if key not in TABLE:\n        return\n    try:\n        pass\n    except ValueError:\n        return None\n    else:\n        return TABLE[key]\n', 1),
    'with_body_has_no_entry_proof': ('    if key not in TABLE:\n        return\n    with effect:\n        return TABLE[key]\n', 1),
    'call_containing_read_runs_after_read': ('    if key not in TABLE:\n        return\n    return effect(TABLE[key])\n', 0),
    'assignment_expression_rebinds_key': ('    if key not in TABLE:\n        return\n    (key := other)\n    return TABLE[key]\n', 1),
    'right_hand_reference_does_not_bind_key': ('    if key not in TABLE:\n        return\n    other = key\n    return TABLE[key]\n', 0),
    'augmented_right_hand_reference_does_not_bind_key': ('    if key not in TABLE:\n        return\n    other += key\n    return TABLE[key]\n', 0),
    'named_expression_right_hand_reference_does_not_bind_key': ('    if key not in TABLE:\n        return\n    (other := key)\n    return TABLE[key]\n', 0),
    'for_header_has_no_entry_proof': ('    if key not in TABLE:\n        return\n    for item in TABLE[key]:\n        pass\n', 1),
    'break_removes_the_miss_from_the_current_block': ('    for item in other:\n        if key not in TABLE:\n            break\n        print(TABLE[key])\n', 0),
    'continue_removes_the_miss_from_the_current_block': ('    for item in other:\n        if key not in TABLE:\n            continue\n        print(TABLE[key])\n', 0),
    'class_body_does_not_inherit_the_enclosing_proof': ('    if key not in TABLE:\n        return\n    class Example:\n        value = TABLE[key]\n', 1),
    'parameter_binding_does_not_rebind_outer_key': ('    if key not in TABLE:\n        return\n    def nested(key):\n        return key\n    return TABLE[key]\n', 0),
    'except_body_can_establish_a_fresh_proof': ('    try:\n        effect()\n    except ValueError:\n        if key not in TABLE:\n            return\n        return TABLE[key]\n', 0),
}


def probe_hc_p020_invalidated():
    from honest_check import build_context
    from honest_check.dispatch_guards import _binds
    from honest_check.rules import _hc_p020

    bad = []
    for case, (source, expected) in CASES.items():
        found = len(_hc_p020(build_context(source.encode(), "case.py", {})))
        bad += [] if found == expected else [f"{case}: {found} findings, expected {expected}"]
    for case, (body, expected) in _COMPLEX.items():
        program = 'TABLE = {"a": 1, "b": 2}\ndef f(key, other, effect):\n' + body
        found = len(_hc_p020(build_context(program.encode(), "case.py", {})))
        if found != expected:
            bad.append(f"{case}: {found} findings, expected {expected}")
    program = (
        b'TABLE = {"a": 1, "b": 2}\n'
        b"async def f(key, blocker):\n"
        b"    if key not in TABLE:\n"
        b"        return\n"
        b"    await blocker\n"
        b"    return TABLE[key]\n"
    )
    if len(_hc_p020(build_context(program, "case.py", {}))) != 1:
        bad.append("await can invalidate proof even without a call expression")
    module_read = b'TABLE = {"a": 1, "b": 2}\nanswer = TABLE[key]\n'
    if len(_hc_p020(build_context(module_read, "case.py", {}))) != 1:
        bad.append("a module-level dispatch read has no function proof")
    context = build_context(b"with manager as key:\n    pass\n", "case.py", {})
    aliases = [node for node in context["nodes"] if node.type == "as_pattern"]
    if len(aliases) != 1 or not _binds(aliases[0], {"key"}) or _binds(aliases[0], {"manager"}):
        bad.append("the context-manager alias binds the key and not the manager")
    return bad
