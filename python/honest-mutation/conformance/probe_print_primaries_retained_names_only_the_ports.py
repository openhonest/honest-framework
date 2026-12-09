# scenario: print_primaries_retained names only the ports
# inherits: hd=python/honest-mutation/honest-mutation.hd::print_primaries_retained -> feature=specs/features/honest-mutation.feature::print_primaries_retained names only the ports -> test=python/honest-mutation/conformance/probe_print_primaries_retained_names_only_the_ports.py::probe_print_primaries_retained_names_only_the_ports
"""print_primaries_retained names only the ports."""

import contextlib
import io

import honest_mutation.run as unit


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")

HELD = {"primaries": [{"port": 5433, "address": "127.0.0.1:5433", "directory": "/secret/one"}, {"port": 5434, "address": "127.0.0.1:5434", "directory": "/secret/two"}]}


def probe_print_primaries_retained_names_only_the_ports():
    bad = []
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        got = unit.print_primaries_retained(HELD)
    check(bad, "answer", got, None)
    check(bad, "one stderr line naming both ports", err.getvalue(), "mutate: replication primary cleanup is incomplete: ports 5433, 5434.\n")
    check(bad, "no path or address", any(word in err.getvalue() for word in ("secret", "127.0.0.1", "/")), False)
    check(bad, "nothing on stdout", out.getvalue(), "")
    closed = io.StringIO()
    closed.close()
    try:
        with contextlib.redirect_stderr(closed):
            unit.print_primaries_retained(HELD)
    except Exception as error:
        bad.append(f"a closed stderr raised {error!r}")
    return bad
