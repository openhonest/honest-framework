"""Preserve the supported honest-test package exports for downstream users."""

import honest_test

# The public names supported by the package.
_EXPECTED = (
    'adversarial_neighbors',
    'build_coverage_report',
    'build_proof_event',
    'build_run_report',
    'call_monitor',
    'check_gate_honesty',
    'check_test_body',
    'classify_mutant_result',
    'classify_predicate',
    'compare_output',
    'compute_expected_status',
    'control_characters',
    'coverage_ratio',
    'detect_mutation',
    'edit_distance_1',
    'emit_proof_event',
    'encoding_variants',
    'enumerate_check_constraints',
    'enumerate_lengths',
    'enumerate_sets',
    'enumerate_test_cases',
    'evaluate_case',
    'extract_css_classes',
    'extract_predicates',
    'fibonacci_sequence',
    'generate_scaffolding',
    'io_monitor',
    'length_extensions',
    'load_under_test',
    'mutate_source',
    'parse_source',
    'print_report',
    'read_config',
    'read_source',
    'read_template',
    'remove_executable',
    'render_report',
    'resolve_call',
    'resolve_supplied_config',
    'run_body_check',
    'run_case',
    'run_cli',
    'run_mutant_suite',
    'run_resolved_call',
    'run_suite',
    'supplied_cases',
    'test_adversarial_state_machine',
    'test_auth_honesty',
    'test_body_violations',
    'test_chain_contracts',
    'test_css_isolation',
    'test_idempotency',
    'test_invalid_transitions',
    'test_persist_schema_contract',
    'test_route_isolation',
    'test_startup_isolation',
    'test_valid_transitions',
    'unicode_confusables',
    'verify_purity',
    'verify_under_monitor',
    'write_coverage',
    'write_scaffolding',
)


def probe_public_exports():
    actual = sorted(honest_test.__all__)
    if actual != list(_EXPECTED):
        return [f"expected public names {list(_EXPECTED)!r}, got {actual!r}"]
    return [
        f"public function {name!r} is missing or not callable"
        for name in _EXPECTED
        if not callable(getattr(honest_test, name, None))
    ]


def run():
    failures = probe_public_exports()
    for failure in failures:
        print(f"FAIL public exports: {failure}")
    return int(bool(failures))
