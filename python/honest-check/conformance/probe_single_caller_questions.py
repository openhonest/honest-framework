# scenario: single_caller_questions identifies a worldless module with one distinct caller
# inherits: hd=python/honest-check/honest-check.hd::single_caller_questions -> feature=specs/features/honest-check.feature::single_caller_questions identifies a worldless module with one distinct caller
"""Inert parsed-declaration controls for HC-REF010."""

from honest_check import check_seams
from honest_design import read_hd


def probe_single_caller_questions():
    cases = (
        ("a seam", True, {}, "", "boundary_in ", ["leaf"], True),
        ("packaging alone", False, {"alpha": ["leaf", "outside"]}, "", "boundary_in ", ["leaf"], True),
        ("same caller in both channels", True, {"alpha": ["leaf", "leaf"]}, "", "boundary_in ", ["leaf"], True),
        ("internal store", True, {}, ' side_effect reads "store:cache"', "boundary_in ", ["leaf"], True),
        ("ambient world", True, {}, ' side_effect reads "clock"', "boundary_in ", ["leaf"], False),
        ("named world", True, {}, ' side_effect reads "file:data"', "boundary_in ", ["leaf"], False),
        ("two callers", True, {"beta": ["leaf"]}, "", "boundary_in ", ["leaf"], False),
        ("no callers", False, {}, "", "boundary_in ", ["leaf"], False),
        ("wrong-role landing", True, {}, "", "", ["leaf"], False),
        ("leaf outside scope", True, {}, "", "boundary_in ", ["alpha"], False),
    )
    failures = []
    paths = {name: f"{name}/{name}.hd" for name in ("alpha", "beta", "leaf")}
    for label, seam, packages, effect, role, scope, expected in cases:
        alpha = ' side_effect reads "leaf.open"' if seam else ""
        declarations = (
            f'module alpha\n  reader fn get : () -> str{alpha}\n',
            'module beta\n  fn relay : () -> str\n',
            f'module leaf\n  {role}fn open : () -> str{effect}\n',
        )
        parsed = [read_hd(text)["ok"]["modules"][0] for text in declarations]
        found = check_seams({module["name"]: module for module in parsed}, paths, packages, set(), scope)
        questions = [item for item in found if item["rule_id"] == "HC-REF010"]
        if bool(questions) != expected or len(questions) > 1:
            failures.append(f"{label}: expected question={expected}, got {questions!r}")
        for question in questions:
            if question.get("context") != "" or question.get("fixable") is not False:
                failures.append(f"{label}: expected a non-fixable question without source context: {question!r}")
            if question["severity"] != "info" or question["source_location"] != paths["leaf"]:
                failures.append(f"{label}: wrong question severity or location: {question!r}")
            if "alpha" not in question["message"] or "leaf" not in question["message"]:
                failures.append(f"{label}: question omits module or caller: {question!r}")
    return failures
