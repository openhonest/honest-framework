"""The three state-machine checks (spec section 5): every declared transition is
correct, every undeclared pair is refused, and every adversarial neighbor of a state or
event is rejected. Each is pure: it reads the machine as data and runs the injected
transition, returning a list of Findings.
"""

from itertools import product

from honest_test._util import _choose, _read_or
from honest_test.generate import adversarial_neighbors

_finding = lambda kind, code, message, location: {"kind": kind, "code": code, "message": message, "location": location}


# inherits: hd=python/honest-test/honest-test-machines.hd::test_valid_transitions -> feature=specs/features/honest-test.feature::test_valid_transitions tests every declared transition -> test=python/honest-test/conformance/probe_test_valid_transitions.py::probe_test_valid_transitions
# hd: test_valid_transitions
def test_valid_transitions(machine, run_transition):
    """Exhaustively test every declared transition (section 5.1): apply each (state, event)
    and fault transition_incorrect when the result is not ok of the expected next state,
    driving transition coverage to 100 by construction."""
    # inherits: hd=python/honest-test/honest-test-machines.hd::_check_declared_transition -> feature=specs/features/honest-test.feature::_check_declared_transition checks one declared transition and reports a wrong next state -> test=python/honest-test/conformance/probe_test_valid_transitions.py::probe_test_valid_transitions
    # hd: _check_declared_transition
    def _check_declared_transition(item):
        (state, event), expected = item
        result = run_transition(machine, state, event)
        correct = _read_or(result, "state", None) == expected
        return _choose(
            correct,
            [],
            [_finding("failure", "transition_incorrect", f"transition ({state!r}, {event!r}) did not reach {expected!r}", "")],
        )

    return [found for item in machine["transitions"].items() for found in _check_declared_transition(item)]


# inherits: hd=python/honest-test/honest-test-machines.hd::test_invalid_transitions -> feature=specs/features/honest-test.feature::test_invalid_transitions tests every undeclared state-event pair -> test=python/honest-test/conformance/probe_test_invalid_transitions.py::probe_test_invalid_transitions
# hd: test_invalid_transitions
def test_invalid_transitions(machine, run_transition):
    """Exhaustively test every (state, event) pair the table does not declare (section 5.2):
    apply the event and fault invalid_transition_accepted when the result is not a
    no_transition fault, because an undeclared pair must be refused."""
    pairs = product(machine["states"], machine["events"])
    undeclared = filter(lambda pair: pair not in machine["transitions"], pairs)

    # inherits: hd=python/honest-test/honest-test-machines.hd::_check_undeclared_transition -> feature=specs/features/honest-test.feature::_check_undeclared_transition checks one undeclared pair and reports a result other than no_transition -> test=python/honest-test/conformance/probe_test_invalid_transitions.py::probe_test_invalid_transitions
    # hd: _check_undeclared_transition
    def _check_undeclared_transition(pair):
        state, event = pair
        result = run_transition(machine, state, event)
        refused = _read_or(result, "code", "") == "no_transition"
        return _choose(
            refused,
            [],
            [_finding("failure", "invalid_transition_accepted", f"undeclared pair ({state!r}, {event!r}) was accepted instead of faulting no_transition", "")],
        )

    return [found for pair in undeclared for found in _check_undeclared_transition(pair)]


# inherits: hd=python/honest-test/honest-test-machines.hd::test_adversarial_state_machine -> feature=specs/features/honest-test.feature::test_adversarial_state_machine tests adversarial neighbors of states and events -> test=python/honest-test/conformance/probe_test_adversarial_state_machine.py::probe_test_adversarial_state_machine
# hd: test_adversarial_state_machine
def test_adversarial_state_machine(machine, run_transition):
    """Test adversarial neighbors of the machine's states and events (section 5.3): each
    neighbor outside the state set fed the first valid event must fault invalid_state, and each
    neighbor outside the event set fed the first valid state must fault invalid_event."""
    first_event = sorted(machine["events"])[0]
    first_state = sorted(machine["states"])[0]

    # inherits: hd=python/honest-test/honest-test-machines.hd::_state_failures -> feature=specs/features/honest-test.feature::_state_failures tests generated states outside the declared state set against the first event -> test=python/honest-test/conformance/probe_test_adversarial_state_machine.py::probe_test_adversarial_state_machine
    # hd: _state_failures
    def _state_failures():
        out = []
        for state in machine["states"]:
            for neighbor in filter(lambda value: value not in machine["states"], adversarial_neighbors(state)):
                result = run_transition(machine, neighbor, first_event)
                rejected = _read_or(result, "code", "") == "invalid_state"
                out.extend(_choose(rejected, [], [_finding("failure", "invalid_state", f"adversarial neighbor of state {state!r} was accepted", "")]))
        return out

    # inherits: hd=python/honest-test/honest-test-machines.hd::_event_failures -> feature=specs/features/honest-test.feature::_event_failures tests generated events outside the declared event set against the first state -> test=python/honest-test/conformance/probe_test_adversarial_state_machine.py::probe_test_adversarial_state_machine
    # hd: _event_failures
    def _event_failures():
        out = []
        for event in machine["events"]:
            for neighbor in filter(lambda value: value not in machine["events"], adversarial_neighbors(event)):
                result = run_transition(machine, first_state, neighbor)
                rejected = _read_or(result, "code", "") == "invalid_event"
                out.extend(_choose(rejected, [], [_finding("failure", "invalid_event", f"adversarial neighbor of event {event!r} was accepted", "")]))
        return out

    return _state_failures() + _event_failures()
