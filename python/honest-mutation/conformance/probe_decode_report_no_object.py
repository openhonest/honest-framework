# scenario: decode_report refuses bytes with no document or a document that is no object
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::decode_report -> feature=specs/features/honest-mutation.feature::decode_report refuses bytes with no document or a document that is no object -> test=python/honest-mutation/conformance/probe_decode_report_no_object.py::probe_decode_report_no_object
"""decode_report refuses bytes with no document or a document that is no object."""

import hashlib

from honest_mutation.report import decode_report


def probe_decode_report_no_object():
    bad = []
    data = b"[]"
    expect = {"report": None, "sha256": hashlib.sha256(data).hexdigest()}
    for name, document in (("no document", None), ("empty array", {"value": [], "defect": None})):
        got = decode_report({"data": data, "document": document})
        if got != expect:
            bad.append(f"{name}: got {got!r}, expected {expect!r}")
    return bad
