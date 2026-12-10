# scenario: remove_executable trusts the attested site kind and does not check that the edit parses
# inherits: hd=python/honest-test/honest-test-removal.hd::remove_executable -> feature=specs/features/honest-test.feature::remove_executable trusts the attested site kind and does not check that the edit parses
"""honest-test conformance: remove_executable trusts the parser's site kind and does not re-parse.

RED probe, written before production code. It imports the real function from the honest_test
package, the declared export, and calls it with data-defined rows. A row states its input in
full and the exact output it must produce. The probe returns failure strings and raises nothing.
The host Python parser and hashlib appear only as test-side controls and oracles; neither is the
function under test.
"""

import ast
import hashlib

from honest_test import remove_executable


def _sha(source):
    return hashlib.sha256(source).hexdigest()


def _ev(digest, start_byte, end_byte, text, site):
    return {"source_digest": digest, "start_byte": start_byte, "end_byte": end_byte, "text": text, "site": site}


_SOURCE = b'if x:\n    return 1\n'
_CASES = [
 {"name": "sole statement attested as statement_with_siblings", "source": _SOURCE,
  "evidence": _ev(_sha(_SOURCE), 10, 18, "return 1", "statement_with_siblings"),
  "expect": {'source': b'if x:\n    \n', 'start_byte': 10, 'end_byte': 18, 'original': 'return 1', 'replacement': ''}, "edited_parses": False},
]


def probe_remove_executable_trusts_site_kind():
    """remove_executable trusts the attested site kind: it returns the RemovedSource with an empty replacement and no refusal, though the edited source does not parse."""
    bad = []
    for case in _CASES:
        try:
            ast.parse(case["expect"]["source"])
            bad.append(f"{case['name']}: control failed, the expected edited source parses")
        except SyntaxError:
            pass
        got = remove_executable(source=case["source"], evidence=case["evidence"])
        if got != case["expect"]:
            bad.append(f"{case['name']}: got {got!r}, expected {case['expect']!r}")
    return bad


def run():
    messages = probe_remove_executable_trusts_site_kind()
    if messages:
        print(f"FAIL HTEST-probe [remove_executable_trusts_site_kind]: {messages}")
    print(f"remove_executable_trusts_site_kind: {0 if messages else 1} passed, {1 if messages else 0} failed, 1 total")
    return 1 if messages else 0


if __name__ == "__main__":
    raise SystemExit(run())
