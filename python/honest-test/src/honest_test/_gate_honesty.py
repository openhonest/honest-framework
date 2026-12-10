"""Pure proof-of-failure checks for declared gates."""

from honest_test._util import _choose, _pick, _read_or

_finding = lambda kind, code, message, location: {"kind": kind, "code": code, "message": message, "location": location}


# inherits: hd=python/honest-test/honest-test-gate.hd::check_gate_honesty -> feature=specs/features/honest-test.feature::check_gate_honesty rejects a gate with no proof or an unbound proof -> test=python/honest-test/conformance/probe_check_gate_honesty.py::probe_check_gate_honesty
# hd: check_gate_honesty
def check_gate_honesty(gates):
    """Verify every declared gate names a proof-of-failure test (section 4.9): a gate with
    no proof is gate_unverified, a proof that asserts only that some exception was raised
    rather than binding the specific failure is gate_proof_unbound."""
    # inherits: hd=python/honest-test/honest-test-gate.hd::_gate_findings -> feature=specs/features/honest-test.feature::_gate_findings rejects a missing or unbound gate proof -> test=python/honest-test/conformance/probe_check_gate_honesty.py::probe_check_gate_honesty
    # hd: _gate_findings
    def _gate_findings(gate):
        proof = _read_or(gate, "proof", None)
        return _pick(
            proof is None,
            lambda: [_finding("rejection", "gate_unverified", f"gate {gate['name']!r} names no proof-of-failure test", gate["location"])],
            lambda: _choose(
                proof["binds_failure"],
                [],
                [_finding("rejection", "gate_proof_unbound", f"gate {gate['name']!r} has a proof that does not bind the specific failure", gate["location"])],
            ),
        )

    return [found for gate in gates for found in _gate_findings(gate)]
