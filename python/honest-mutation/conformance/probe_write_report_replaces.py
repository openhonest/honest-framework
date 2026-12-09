# scenario: write_report replaces the target with the whole content
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::write_report -> feature=specs/features/honest-mutation.feature::write_report replaces the target with the whole content -> test=python/honest-mutation/conformance/probe_write_report_replaces.py::probe_write_report_replaces
"""write_report replaces the target with the whole content."""

import os
import pathlib
import sys
import tempfile

from honest_mutation.report import write_report


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


_EVENTS = []
_LIVE = []


def _hook(event, args):
    if _LIVE and event in ("open", "os.rename") and isinstance(args[0], (str, bytes)):
        _EVENTS.append((event, [os.path.realpath(os.fsdecode(a)) for a in args[:2 if event == "os.rename" else 1]]))


sys.addaudithook(_hook)


def watched(call):
    del _EVENTS[:]
    _LIVE.append(True)
    try:
        return call(), list(_EVENTS)
    finally:
        _LIVE.clear()


def under(events, root):
    base = os.path.realpath(root) + os.sep
    return sorted({os.path.relpath(p[-1], base) for _, p in events if p[-1].startswith(base)})


def probe_write_report_replaces():
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        target = pathlib.Path(tmp, "sub", "out.json")
        target.parent.mkdir()
        target.write_bytes(b"old old old old\n")
        os.link(target, pathlib.Path(tmp, "keep"))
        content = b"new\x00" * 5000
        result, events = watched(lambda: write_report(str(target), content))
        check(bad, "result", result, {"written": True, "fault": None})
        check(bad, "content", target.read_bytes() == content, True)
        check(bad, "old file left intact", pathlib.Path(tmp, "keep").read_bytes(), b"old old old old\n")
        renames = [paths for event, paths in events if event == "os.rename"]
        check(bad, "replace from the same directory", [(os.path.dirname(s) == os.path.dirname(d), d == os.path.realpath(target)) for s, d in renames], [(True, True)])
        check(bad, "no temporary left", sorted(os.listdir(target.parent)), ["out.json"])
    return bad
