# scenario: list_definitions lists every function and class definition with its span and digest
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::list_definitions -> feature=specs/features/honest-mutation.feature::list_definitions lists every function and class definition with its span and digest -> test=python/honest-mutation/conformance/probe_list_definitions_spans.py::probe_list_definitions_spans
"""list_definitions lists every function and class definition with its span and digest."""

from honest_parse import parse
import hashlib

from honest_mutation.report import list_definitions


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def probe_list_definitions_spans():
    bad = []
    source = "# \u00e9\nX = 1\n@wrap\ndef f():\n    return 1\n\n\nclass C:\n    def m(self):\n        return 2\n".encode()
    def definition(text):
        start = source.index(text)
        return {"sha256": sha(text), "span": {"start_byte": start, "end_byte": start + len(text)}}
    expected = [definition(b"def f():\n    return 1"), definition(b"class C:\n    def m(self):\n        return 2"), definition(b"def m(self):\n        return 2")]
    got = sorted(list_definitions(source, parse(source, "python").root_node), key=lambda d: d["span"]["start_byte"])
    check(bad, "definitions", got, expected)
    check(bad, "first span", got[0]["span"] if got else None, {"start_byte": 17, "end_byte": 38})
    return bad
