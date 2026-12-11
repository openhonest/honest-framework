"""honest-test conformance: test_adversarial_state_machine — neighbors must be rejected.

The spec (§5.3): for each state, feed each adversarial neighbor of that state the first valid
event and emit an invalid_state failure when the neighbor is accepted; for each event, feed
the first valid state each adversarial neighbor and emit an invalid_event failure when the
neighbor is accepted. The neighbors come from adversarial_neighbors.

The machine under test is a REAL honest-type state_machine, whose states and events are
frozensets (not subscriptable lists). The real honest-type `transition` is injected for the
pass path (every unknown token faults invalid_state/invalid_event, so no findings), and a
buggy runner that accepts every token is injected for the fail path (both an invalid_state
and an invalid_event failure). Using the real machine shape is what exercises the check
against what honest-type actually produces.

No classes, no mocks. It calls the real honest_test.test_adversarial_state_machine.
"""

from honest_type import state_machine, transition

from honest_test import test_adversarial_state_machine


def _machine():
    return state_machine(
        {"locked", "unlocked"},
        {"coin", "push"},
        {
            ("locked", "coin"): "unlocked",
            ("locked", "push"): "locked",
            ("unlocked", "push"): "locked",
            ("unlocked", "coin"): "unlocked",
        },
        "locked",
    )


def _accepts_everything(machine, state, event):
    """Buggy runner: never faults — it accepts every token, returning a declared state."""
    return {"state": machine["initial"]}


def probe_test_adversarial_state_machine():
    bad = []
    machine = _machine()

    clean = test_adversarial_state_machine(machine, transition)
    if clean != []:
        bad.append(f"rejecting every adversarial neighbor should yield no findings, got {len(clean)} finding(s)")

    flagged = test_adversarial_state_machine(machine, _accepts_everything)
    if not flagged:
        bad.append("accepting adversarial neighbors should yield findings, got none")
    codes = {f.get("code") for f in flagged}
    if not codes <= {"invalid_state", "invalid_event"}:
        bad.append(f"adversarial findings should be invalid_state or invalid_event, got {codes}")
    if "invalid_state" not in codes:
        bad.append("an accepted adversarial state neighbor should yield an invalid_state failure")
    if "invalid_event" not in codes:
        bad.append("an accepted adversarial event neighbor should yield an invalid_event failure")
    for f in flagged:
        if f.get("kind") != "failure":
            bad.append(f"an adversarial finding should be a failure, got kind {f.get('kind')!r}")
            break
    overlapping = state_machine(
        {"bat", "cat"}, {"go", "no"}, {("bat", "go"): "cat"}, "bat",
    )
    overlap_findings = test_adversarial_state_machine(overlapping, transition)
    if overlap_findings:
        bad.append(f"declared neighbors are valid inputs: {overlap_findings!r}")
    return bad


def run():
    messages = probe_test_adversarial_state_machine()
    if messages:
        print(f"FAIL HTEST-probe [test_adversarial_state_machine]: {messages}")
    print(f"test_adversarial_state_machine: {0 if messages else 1} passed, {1 if messages else 0} failed, 1 total")
    return 1 if messages else 0


if __name__ == "__main__":
    raise SystemExit(run())
