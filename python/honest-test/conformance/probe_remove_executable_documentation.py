# scenario: remove_executable refuses verified documentation evidence under the documentation policy
# inherits: hd=python/honest-test/honest-test-removal.hd::remove_executable -> feature=specs/features/honest-test.feature::remove_executable refuses verified documentation evidence under the documentation policy
"""honest-test conformance: remove_executable refuses documentation under the policy.

RED probe, written before production code. It imports the real function from the honest_test
package, the declared export, and calls it with data-defined rows. A row states its input in
full and the exact output it must produce. The probe returns failure strings and raises nothing.
The host Python parser and hashlib appear only as test-side controls and oracles; neither is the
function under test.
"""

import copy
import hashlib

from honest_test import remove_executable


def _sha(source):
    return hashlib.sha256(source).hexdigest()


def _ev(digest, start_byte, end_byte, text, site):
    return {"source_digest": digest, "start_byte": start_byte, "end_byte": end_byte, "text": text, "site": site}


_SOURCE = b'def f():\n    """Doc."""\n    return 1\n'
_CASES = [
 {"name": "documentation evidence that matches the source exactly", "source": _SOURCE,
  "evidence": _ev(_sha(_SOURCE), 13, 23, '"""Doc."""', "documentation"),
  "expect": {'reason': 'documentation_policy_pending', 'detail': 'documentation removal awaits scoped deletion evidence'}},
 {"name": "the same span attested as a removable statement is removed, so the refusal comes from the site kind", "source": _SOURCE,
  "evidence": _ev(_sha(_SOURCE), 13, 23, '"""Doc."""', "statement_with_siblings"),
  "expect": {'source': b'def f():\n    \n    return 1\n', 'start_byte': 13, 'end_byte': 23, 'original': '"""Doc."""', 'replacement': ''}},
]


def probe_remove_executable_documentation():
    """remove_executable refuses verified documentation evidence with documentation_policy_pending and returns no edited source."""
    bad = []
    for case in _CASES:
        got = remove_executable(source=case["source"], evidence=case["evidence"])
        if got != case["expect"]:
            bad.append(f"{case['name']}: got {got!r}, expected {case['expect']!r}")
    return bad


def run():
    messages = probe_remove_executable_documentation()
    if messages:
        print(f"FAIL HTEST-probe [remove_executable_documentation]: {messages}")
    print(f"remove_executable_documentation: {0 if messages else 1} passed, {1 if messages else 0} failed, 1 total")
    return 1 if messages else 0


if __name__ == "__main__":
    raise SystemExit(run())
