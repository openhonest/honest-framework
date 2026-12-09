# scenario: law_fault names why a law list refuses a module
# inherits: hd=python/honest-mutation/honest-mutation.hd::law_fault -> feature=specs/features/honest-mutation.feature::law_fault names why a law list refuses a module -> test=python/honest-mutation/conformance/probe_law_fault.py::probe_law_fault
"""law_fault names why a law list refuses a module."""

import honest_mutation.run as unit

from _support import check


def probe_law_fault():
    function = getattr(unit, "law_fault", None)
    if function is None:
        return ["law_fault is absent"]
    bad = []
    for label, arguments, code in (("unreadable", (None, None, True), "replication_laws_unusable"), ("required and empty", ([], None, True), "replication_laws_missing"),
                                   ("no job directory", (["a_law"], ["a_law"], False), "replication_laws_unsupported"), ("accepted", (["a_law"], ["a_law"], True), None),
                                   ("optional and empty", ([], [], False), None)):
        answer = function(*arguments)
        check(bad, label, None if answer is None else answer["code"], code)
        check(bad, f"{label} advice", answer is None or bool(answer["advice"]), True)
    return bad
