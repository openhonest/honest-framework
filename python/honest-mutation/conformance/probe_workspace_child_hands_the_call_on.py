# scenario: child hands its arguments to run_in_workspace and does nothing else
# inherits: hd=python/honest-mutation/honest-mutation-workspace.hd::child -> feature=specs/features/honest-mutation-workspace.feature::child hands its arguments to run_in_workspace and does nothing else -> test=python/honest-mutation/conformance/probe_workspace_child_hands_the_call_on.py::probe_workspace_child_hands_the_call_on
"""child hands its arguments to run_in_workspace and does nothing else."""

import _workspace


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def probe_workspace_child_hands_the_call_on():
    bad = []
    if getattr(_workspace, "run_in_workspace", None) is None:
        return ["run_in_workspace is absent: child is a door with no orchestrator behind it"]
    real, seen, answer = _workspace.run_in_workspace, [], ({"k": "v"}, "stand-in")
    payload, environment = {"a": "b"}, {"E": "1"}
    try:
        _workspace.run_in_workspace = lambda *given: seen.append(given) or answer
        got = _workspace.child("/some/root", "program.py", payload, "/some/cwd", environment, 0)
        check(bad, "the answer is the orchestrator's", got is answer, True)
        check(bad, "one call, with the six arguments in order and unchanged", [(call[0], call[1], call[2] is payload, call[3], call[4] is environment, call[5], len(call)) for call in seen],
              [("/some/root", "program.py", True, "/some/cwd", True, 0, 6)])
        refusal = RuntimeError("stand-in fault")

        def refuse(*given):
            raise refusal
        _workspace.run_in_workspace = refuse
        try:
            _workspace.child("/some/root", "program.py", payload, "/some/cwd", environment, 0)
            bad.append("a fault was swallowed")
        except RuntimeError as error:
            check(bad, "the fault reaches the caller as it was raised", error is refusal, True)
    finally:
        _workspace.run_in_workspace = real
    return bad
