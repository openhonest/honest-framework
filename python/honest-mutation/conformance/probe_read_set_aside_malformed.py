# scenario: read_set_aside answers NOTHING for each form of malformed record
# inherits: hd=python/honest-mutation/honest-mutation.hd::read_set_aside -> feature=specs/features/honest-mutation.feature::read_set_aside answers NOTHING for each form of malformed record
"""read_set_aside answers NOTHING for each form of malformed record."""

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


def probe_read_set_aside_malformed():
    bad = []
    cases = {"not UTF-8": b'{"a":"\xff"}', "not JSON": b"{", "refused number": b'{"a":' + b"1" * 5000 + b"}",
             "past the nesting limit": b'{"a":' + b"[" * 200000 + b"]" * 200000 + b"}", "repeated key": b'{"a":"b","a":"c"}',
             "array": b"[]", "non-string value": b'{"a":1}', "surrogate key": b'{"\\ud800":"b"}', "surrogate value": b'{"a":"\\ud800"}'}
    for label, data in cases.items():
        check(bad, label, read(data), None)
    return bad
