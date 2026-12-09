# scenario: required_laws refuses an empty list of an isolated module
# inherits: hd=python/honest-mutation/honest-mutation.hd::required_laws -> feature=specs/features/honest-mutation.feature::required_laws refuses an empty list of an isolated module -> test=python/honest-mutation/conformance/probe_required_laws.py::probe_required_laws
"""required_laws refuses an empty list of an isolated module."""

import honest_mutation.run as unit

from _support import check


def probe_required_laws():
    function = getattr(unit, "required_laws", None)
    if function is None:
        return ["required_laws is absent"]
    bad = []
    for module, listed, answer in (("persist", [], None), ("persist", ["a_law"], ["a_law"]), ("persist", None, None),
                                   ("fx", [], []), ("fx", ["a_law"], ["a_law"]), ("fx", None, None)):
        check(bad, f"{module} {listed}", function(module, listed), answer)
    return bad
