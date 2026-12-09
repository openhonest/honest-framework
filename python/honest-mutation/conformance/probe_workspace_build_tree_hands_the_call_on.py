# scenario: build_tree hands its arguments to make_workspace and does nothing else
# inherits: hd=python/honest-mutation/honest-mutation-workspace.hd::build_tree -> feature=specs/features/honest-mutation-workspace.feature::build_tree hands its arguments to make_workspace and does nothing else -> test=python/honest-mutation/conformance/probe_workspace_build_tree_hands_the_call_on.py::probe_workspace_build_tree_hands_the_call_on
"""build_tree hands its arguments to make_workspace and does nothing else."""

import _workspace


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def probe_workspace_build_tree_hands_the_call_on():
    bad = []
    if getattr(_workspace, "make_workspace", None) is None:
        return ["make_workspace is absent: build_tree is a door with no orchestrator behind it"]
    real, seen, answer = _workspace.make_workspace, [], object()
    files = {"f.txt": "text"}
    try:
        _workspace.make_workspace = lambda *given: seen.append(given) or answer
        got = _workspace.build_tree("/some/root", files)
        check(bad, "the answer is the orchestrator's", got is answer, True)
        check(bad, "one call, with the arguments in order and unchanged", [(call[0], call[1] is files, len(call)) for call in seen], [("/some/root", True, 2)])
        refusal = RuntimeError("workspace.refused")

        def refuse(*given):
            raise refusal
        _workspace.make_workspace = refuse
        try:
            _workspace.build_tree("/some/root", files)
            bad.append("a refusal was swallowed")
        except RuntimeError as error:
            check(bad, "the refusal reaches the caller as it was raised", error is refusal, True)
    finally:
        _workspace.make_workspace = real
    return bad
