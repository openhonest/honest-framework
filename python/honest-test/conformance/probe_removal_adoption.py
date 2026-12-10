# scenario: _removal_mutants adopts the executable planner without changing legacy candidates
# inherits: hd=python/honest-test/honest-test.hd::_removal_mutants -> feature=specs/features/honest-test.feature::_removal_mutants adopts the executable planner without changing legacy candidates
"""Check parser evidence and the preserved legacy removal candidates."""

import hashlib
from unittest.mock import patch

from honest_test import analyze, mutate_source, remove_executable


def probe_removal_adoption():
    source = (
        "# café\r\n"
        "if flag:\r\n"
        "    before()\r\n"
        "elif other:\r\n"
        "    selected()\r\n"
        "else:\r\n"
        "    after()\r\n"
        "for member in members:\r\n"
        "    run()\r\n"
        "else:\r\n"
        "    finish()\r\n"
        "def f():\r\n"
        "    first(); second()\r\n"
        "    final()\r\n"
        "def trailing(): single();\r\n"
    )
    raw = source.encode("utf-8")
    seen = []
    digest = hashlib.sha256(raw).hexdigest()

    def inspect_removal(snapshot, evidence):
        seen.append((snapshot, evidence))
        if evidence["text"] == "before()":
            return {"reason": "unsupported_site", "detail": "injected refusal"}
        return remove_executable(snapshot, evidence)

    with patch.object(analyze, "remove_executable", inspect_removal, create=True):
        candidates = mutate_source(source)

    if isinstance(candidates, dict):
        return [f"valid source returned a fault: {candidates!r}"]
    elif_arm = "elif other:\r\n    selected()"
    else_arm = "else:\r\n    after()"
    expected = [
        ("before()", "sole_statement"),
        (elif_arm, "alternative_arm"),
        ("selected()", "sole_statement"),
        (else_arm, "alternative_arm"),
        ("after()", "sole_statement"),
        ("run()", "sole_statement"),
        ("finish()", "sole_statement"),
        ("final()", "statement_with_siblings"),
    ]
    actual = [(entry["text"], entry["site"]) for _, entry in seen]
    if actual != expected:
        return [f"unexpected planner sites or order: {actual!r}"]
    for snapshot, entry in seen:
        original = entry["text"].encode("utf-8")
        start = raw.index(original)
        if snapshot != raw or entry != {
            "source_digest": digest,
            "start_byte": start,
            "end_byte": start + len(original),
            "text": entry["text"],
            "site": entry["site"],
        }:
            return [f"planner received incorrect source evidence: {entry!r}"]
    removals = [(m["original"], m["replacement"]) for m in candidates if m["change_kind"] == "line_removal"]
    wanted = [
        (elif_arm, ""), ("selected()", "pass"), (else_arm, ""), ("after()", "pass"),
        ("run()", "pass"), ("else:\r\n    finish()", ""), ("finish()", "pass"),
        ("second()", ""), ("final()", ""), ("single()", "pass"),
    ]
    if removals != wanted:
        return [f"unexpected removal inventory after planner refusal: {removals!r}"]
    return []


def run():
    failures = probe_removal_adoption()
    for failure in failures:
        print(f"FAIL removal adoption: {failure}")
    return int(bool(failures))
