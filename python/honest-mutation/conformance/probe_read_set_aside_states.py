# scenario: read_set_aside answers empty for an absent record and NOTHING for a bad one
# inherits: hd=python/honest-mutation/honest-mutation.hd::read_set_aside -> feature=specs/features/honest-mutation.feature::read_set_aside answers empty for an absent record and NOTHING for a bad one
"""read_set_aside answers empty for an absent record and NOTHING for a bad one."""

import os
import tempfile

from honest_mutation.run import read_set_aside


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def read(data):
    with tempfile.TemporaryDirectory() as root:
        path = os.path.join(root, "honest-m", "conformance", "mutants_setaside.json")
        os.makedirs(os.path.dirname(path))
        match data:
            case "absent":
                pass
            case "directory":
                os.mkdir(path)
            case "unreadable":
                with open(path, "wb") as handle:
                    handle.write(b"{}")
                os.chmod(path, 0)
            case _:
                with open(path, "wb") as handle:
                    handle.write(data)
        try:
            return read_set_aside(root, "m")
        except BaseException as error:
            return "raised " + type(error).__name__


def probe_read_set_aside_states():
    bad = []
    for label, data, expect in (("absent", "absent", {}), ("well formed", b'{"a":"b"}', {"a": "b"}), ("malformed", b"{", None), ("unreadable", "unreadable", None)):
        check(bad, label, read(data), expect)
    return bad
