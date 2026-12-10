# scenario: plan_removal refuses an unknown site value as ambiguous_site when the integrity checks pass
# inherits: hd=python/honest-test/honest-test-removal.hd::plan_removal -> feature=specs/features/honest-test.feature::plan_removal refuses an unknown site value as ambiguous_site when the integrity checks pass
"""honest-test conformance: plan_removal refuses unknown site values, including an unhashable list, as ambiguous_site.

RED probe, written before production code. It imports the real function from the honest_test
package, the declared export, and calls it with data-defined rows. A row states its input in
full and the exact output it must produce. The probe returns failure strings and raises nothing.
The host Python parser and hashlib appear only as test-side controls and oracles; neither is the
function under test.
"""

import hashlib

from honest_test.removal import plan_removal


def _sha(source):
    return hashlib.sha256(source).hexdigest()


def _ev(digest, start_byte, end_byte, text, site):
    return {"source_digest": digest, "start_byte": start_byte, "end_byte": end_byte, "text": text, "site": site}


_CASES = [
 {"name": "unknown site 'Documentation': a case variant of documentation", "source": b'a = 1\n', "evidence": _ev(_sha(b'a = 1\n'), 0, 5, 'a = 1', 'Documentation'),
  "expect": {'reason': 'ambiguous_site', 'detail': 'evidence does not resolve to one statement or one if-statement arm'}},
 {"name": "unknown site 'Unresolved': a case variant of unresolved", "source": b'a = 1\n', "evidence": _ev(_sha(b'a = 1\n'), 0, 5, 'a = 1', 'Unresolved'),
  "expect": {'reason': 'ambiguous_site', 'detail': 'evidence does not resolve to one statement or one if-statement arm'}},
 {"name": "unknown site 'statement': a str that is none of the six site words", "source": b'a = 1\n', "evidence": _ev(_sha(b'a = 1\n'), 0, 5, 'a = 1', 'statement'),
  "expect": {'reason': 'ambiguous_site', 'detail': 'evidence does not resolve to one statement or one if-statement arm'}},
 {"name": "unknown site ' sole_statement': a site word with a leading space", "source": b'a = 1\n', "evidence": _ev(_sha(b'a = 1\n'), 0, 5, 'a = 1', ' sole_statement'),
  "expect": {'reason': 'ambiguous_site', 'detail': 'evidence does not resolve to one statement or one if-statement arm'}},
 {"name": "unknown site 'alternative_arm ': a site word with a trailing space", "source": b'a = 1\n', "evidence": _ev(_sha(b'a = 1\n'), 0, 5, 'a = 1', 'alternative_arm '),
  "expect": {'reason': 'ambiguous_site', 'detail': 'evidence does not resolve to one statement or one if-statement arm'}},
 {"name": "unknown site '': the empty str", "source": b'a = 1\n', "evidence": _ev(_sha(b'a = 1\n'), 0, 5, 'a = 1', ''),
  "expect": {'reason': 'ambiguous_site', 'detail': 'evidence does not resolve to one statement or one if-statement arm'}},
 {"name": 'unknown site None: a non-str value', "source": b'a = 1\n', "evidence": _ev(_sha(b'a = 1\n'), 0, 5, 'a = 1', None),
  "expect": {'reason': 'ambiguous_site', 'detail': 'evidence does not resolve to one statement or one if-statement arm'}},
 {"name": 'unknown site 7: an int', "source": b'a = 1\n', "evidence": _ev(_sha(b'a = 1\n'), 0, 5, 'a = 1', 7),
  "expect": {'reason': 'ambiguous_site', 'detail': 'evidence does not resolve to one statement or one if-statement arm'}},
 {"name": "unknown site ['documentation']: an unhashable list", "source": b'a = 1\n', "evidence": _ev(_sha(b'a = 1\n'), 0, 5, 'a = 1', ['documentation']),
  "expect": {'reason': 'ambiguous_site', 'detail': 'evidence does not resolve to one statement or one if-statement arm'}},
]


def probe_plan_removal_unknown_site():
    """plan_removal refuses every unknown site value with ambiguous_site and the exact fixed detail, equal to the refusal for site unresolved, raises nothing and returns no RemovalPlan."""
    bad = []
    reference = plan_removal(source=b'a = 1\n', evidence=_ev(_sha(b'a = 1\n'), 0, 5, "a = 1", "unresolved"))
    if reference != {'reason': 'ambiguous_site', 'detail': 'evidence does not resolve to one statement or one if-statement arm'}:
        bad.append(f"the unresolved control answered {reference!r}")
    for case in _CASES:
        try:
            got = plan_removal(source=case["source"], evidence=case["evidence"])
        except Exception as fault:
            bad.append(f"{case['name']}: raised {type(fault).__name__}: {fault}")
            continue
        if got != case["expect"]:
            bad.append(f"{case['name']}: got {got!r}, expected {case['expect']!r}")
        if got != reference:
            bad.append(f"{case['name']}: refusal differs from the one for site unresolved: {got!r}")
        if isinstance(got, dict) and "replacement" in got:
            bad.append(f"{case['name']}: returned a RemovalPlan {got!r}")
    return bad


def run():
    messages = probe_plan_removal_unknown_site()
    if messages:
        print(f"FAIL HTEST-probe [plan_removal_unknown_site]: {messages}")
    print(f"plan_removal_unknown_site: {0 if messages else 1} passed, {1 if messages else 0} failed, 1 total")
    return 1 if messages else 0


if __name__ == "__main__":
    raise SystemExit(run())
