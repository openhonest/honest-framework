# scenario: print_replication_refusal writes the unparsed lines and the cause
# inherits: hd=python/honest-mutation/honest-mutation.hd::print_replication_refusal -> feature=specs/features/honest-mutation.feature::print_replication_refusal writes the unparsed lines and the cause -> test=python/honest-mutation/conformance/probe_print_replication_refusal.py::probe_print_replication_refusal
"""print_replication_refusal writes the unparsed lines and the cause."""

import contextlib
import io

import honest_mutation.run as unit

from _support import check


def probe_print_replication_refusal():
    function = getattr(unit, "print_replication_refusal", None)
    if function is None:
        return ["print_replication_refusal is absent"]
    bad, fault = [], {"code": "listener_unverified", "advice": "listener startup is unavailable"}
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        function("persist", ["a.py"], fault)
    lines = err.getvalue().splitlines()
    check(bad, "nothing on stdout", out.getvalue(), "")
    check(bad, "lines", lines, ["mutate: honest-persist \u2014 a.py did not parse, no mutants",
                                "mutate: honest-persist \u2014 refused before any database work. listener_unverified: listener startup is unavailable. No suite of this module ran."])
    closed = io.StringIO()
    closed.close()
    with contextlib.redirect_stderr(closed):
        function("persist", [], fault)
    return bad
