"""Apply the generated edits at their declared spans and run inert source controls."""

from contextlib import chdir, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

import honest_test
from honest_test import mutate_source, parse_source
from _cleanup_control import run_mutant_suite, run_suite
from honest_test.analyze import _literal_key, _unique_edits, read_numeric_inventory
from honest_test.mutation_spans import apply_verified_mutation, build_mutation_span_index


def _changes(source, family):
    index = build_mutation_span_index(parse_source(source), source)
    found = []
    for change in mutate_source(source):
        if change["change_kind"] == family:
            application = apply_verified_mutation(source, index, change)
            found.append((change["original"], change["replacement"], application))
    return found


def _edits(source, family):
    return [(original, replacement, app["edits"][0]["source"])
            for original, replacement, app in _changes(source, family)]


def probe_number_directions():
    source = "answer = 0**2 + 0xA + 1.5 + 2j\n"
    edits = _edits(source, "number_shift")
    expected = [
        ("0", "(-1)", "answer = (-1)**2 + 0xA + 1.5 + 2j\n"),
        ("0", "1", "answer = 1**2 + 0xA + 1.5 + 2j\n"),
        ("2", "1", "answer = 0**1 + 0xA + 1.5 + 2j\n"),
        ("2", "3", "answer = 0**3 + 0xA + 1.5 + 2j\n"),
        ("0xA", "9", "answer = 0**2 + 9 + 1.5 + 2j\n"),
        ("0xA", "11", "answer = 0**2 + 11 + 1.5 + 2j\n"),
        ("1.5", "0.5", "answer = 0**2 + 0xA + 0.5 + 2j\n"),
        ("1.5", "2.5", "answer = 0**2 + 0xA + 2.5 + 2j\n"),
    ]
    if edits != expected:
        return [f"number shifts at exact sites: {edits!r}"]
    if _edits("value = 1e400 + 1e20", "number_shift"):
        return ["non-finite and rounding-identity shifts must stay outside the inventory"]
    huge = "9" * 400
    edits = _edits(f"value = {huge}", "number_shift")
    if [replacement for _, replacement, _ in edits] != [str(int(huge) - 1), str(int(huge) + 1)]:
        return ["integer shifts must not pass arbitrarily large Python integers through a float"]
    return []


def probe_predicate_negation():
    source = (
        "if not ready:\n    answer = False\nelif ready and active:\n    answer = True\n"
        "while waiting:\n    pass\nif active:\n    pass\n"
        "answer = (left # keep left\n if pick_left else right)\nassert present, 'missing'\n"
        "accepted = [x for x in values if # keep filter\n eligible]\n"
        "match item:\n    case value if ready_to_match:\n        pass\n"
    )
    edits = _edits(source, "condition_flip")
    pairs = [(original, replacement) for original, replacement, _ in edits]
    expected = {("not", ""), ("and", "or"), ("ready and active", "not (ready and active)"),
                ("waiting", "not (waiting)"), ("active", "not (active)"),
                ("pick_left", "not (pick_left)"), ("present", "not (present)"),
                ("eligible", "not (eligible)"), ("ready_to_match", "not (ready_to_match)")}
    return [] if set(pairs) == expected and len(pairs) == len(expected) else [f"parsed condition edits: {pairs!r}"]


def probe_result_pair():
    source = "from honest_type.types import ok as yes, err as no\nleft = yes('one')\nright = no('two')\n"
    edits = _edits(source, "result_swap")
    expected = [("yes", "no", source.replace("yes('one')", "no('one')")),
                ("no", "yes", source.replace("no('two')", "yes('two')"))]
    shadowed = source + "def f(yes):\n    return yes('local')\n"
    invalid = "def ok(value):\n    return value\nanswer = ok('bare')\n"
    relative = source.replace("from honest_type", "from .honest_type")
    same_line = "from honest_type.types import ok, err; outcome = ok(1)\n"
    if _edits(same_line, "result_swap") != [("ok", "err", same_line.replace("ok(1)", "err(1)"))]:
        return ["a bound call later on the same line must be eligible"]
    dynamic = [source + f"{name}()\n" for name in ("eval", "exec", "globals", "locals")]
    collisions = "from honest_type.types import ok as pair, err as pair\nresult = pair(1)\n"
    same_import_rebind = "from honest_type.types import ok as yes, err as no, other as yes\nresult = yes(1)\n"
    wildcard = source + "from another_module import *\n"
    duplicate = source + "from another_module import unrelated as yes\n"
    before_binding = "early = ok(1)\nfrom honest_type.types import ok, err\n"
    invalid_python = "value = 01\n"
    namespace_rebindings = {
        "aliased import": "from builtins import globals as namespace\nnamespace()['yes'] = str",
        "qualified builtin": "import builtins as ns\nns.globals()['yes'] = str",
        "stored builtin": "namespace = globals\nnamespace()['yes'] = str",
        "vars on this module": "import sys\nvars(sys.modules[__name__])['yes'] = str",
    }
    prefix = source.partition("\n")[0]
    for label, body in namespace_rebindings.items():
        unsafe = f"{prefix}\n{body}\nleft = yes('one')\n"
        if _edits(unsafe, "result_swap"):
            return [f"{label} can rebind the imported constructor but still supplied swap evidence"]
    inert_spellings = "# globals, locals, vars, eval and exec\nexample = 'globals locals vars eval exec'\n"
    inert = inert_spellings + source
    if _edits(inert, "result_swap") != [(a, b, inert_spellings + changed) for a, b, changed in expected]:
        return ["namespace builtin spellings in comments or strings should not invalidate the proof"]
    excluded = [shadowed, invalid, relative, collisions, same_import_rebind, wildcard, duplicate, before_binding, invalid_python, *dynamic]
    if edits != expected or any(_edits(item, "result_swap") for item in excluded):
        return [f"paired legacy constructor evidence: {edits!r}"]
    return []


def probe_clause_deletion():
    first = "emit('é')"
    middle = "relay(\r\n\t\tvalue,\r\n\t)"
    last = "return value"
    statements = f"\r\n\r\ndef f(value):\r\n\t{first}  # keep\r\n\t{middle}\r\n\t{last}\r\n"
    elif_arm = "elif y:\r\n    second()\r\n    third()"
    else_arm = "else:\r\n    final()"
    arms = f"\n# café\r\nif x: first()\r\n{elif_arm}\r\nelif z: fourth()\r\n{else_arm}\r\n"
    examples = [
        (statements, [(first, ""), (middle, ""), (last, "")]),
        (arms, [("first()", "pass"), (elif_arm, ""), ("second()", ""), ("third()", ""),
                ("elif z: fourth()", ""), ("fourth()", "pass"), (else_arm, ""), ("final()", "pass")]),
        ("def f():\n    return 1\n    \\\n    # keep\n", [("return 1", "pass")]),
        ("match x:\n    case 1: a()\n    case _: b()\n", [("a()", "pass"), ("b()", "pass")]),
    ]
    for sample, sites in examples:
        expected = [(old, new, sample.replace(old, new, 1)) for old, new in sites]
        edits = _edits(sample, "line_removal")
        if edits != expected:
            return [f"expected exact removal spans {expected!r}, got {edits!r}"]
        for _, _, edited in edits:
            compile(edited, "<synthetic removal>", "exec")

    source = "if False:\n    print('old')\nelse:\n    print('real')\n"
    full = _edits(source, "line_removal")
    target = "if False:\n    print('old')\n\n"
    if [text for original, _, text in full if original.startswith("else:")] != [target]:
        return [f"complete branch arm deletion: {full!r}"]
    if run_mutant_suite(target) != {"output": "", "completed": True}:
        return ["removing the entire selected branch arm must leave executable source"]
    suite = "def f():\n    \"documentation\"\n    first = 1; last = 2\n    return last\n"
    candidates = _edits(suite, "line_removal")
    if any('documentation' in original for original, _, _ in candidates):
        return ["documentation removal is outside executable deletion"]
    if any(original == "first = 1" for original, _, _ in candidates):
        return ["a removal that leaves an orphan semicolon must be refused"]
    commented = "def f():\n    return 1\n    # leave the comment\n"
    comment_changes = _edits(commented, "line_removal")
    if comment_changes != [("return 1", "pass", "def f():\n    pass\n    # leave the comment\n")]:
        return [f"comments neither count as executable siblings nor become removal sites: {comment_changes!r}"]
    if _edits("match value:\n    case _:\n        pass\n", "line_removal"):
        return ["a sole case arm and its pass leave no valid executable deletion"]
    elif_source = "if False:\n    pass\nelif True:\n    pass\n"
    if not any(original.startswith("elif ") for original, _, _ in _edits(elif_source, "line_removal")):
        return ["a complete elif arm must be eligible for deletion"]
    if any(old == ";" for old, _, _ in _edits("def f(): value = 1;\n", "line_removal")):
        return ["trailing syntax punctuation is outside executable statement removal"]
    lone = "def f():\n    return 1\n"
    if ("return 1", "pass", "def f():\n    pass\n") not in _edits(lone, "line_removal"):
        return ["the sole statement in a required suite must become pass"]
    with TemporaryDirectory() as directory, chdir(directory):
        root = Path(directory)
        (root / "clause.py").write_text(source, encoding="utf-8")
        with redirect_stdout(StringIO()):
            report = run_suite(directory)
        for key, expected in (("mutation_total", 7), ("mutation_caught", 5)):
            if report.get(key) != expected:
                return [f"normal run_suite must measure the exact clause changes: {report!r}"]
    return []


def probe_sibling_keys():
    source = "values = {'a': 3, 'é': 2}; equivalent = {1: 'x', True: 'y'}\n"
    changes = _edits(source, "membership_change")
    wanted = [("'a'", "'é'", source.replace("'a'", "'é'")),
              ("'é'", "'a'", source.replace("'é'", "'a'"))]
    if changes != wanted:
        return [f"unequal immediate sibling keys only: {changes!r}"]
    mixed = "values = {name: 1, 'a': {\"inner\": 2}, 'a': 3, 'b': 4}\n"
    repeated = _edits(mixed, "membership_change")
    if len(repeated) != 3 or any("name" in (old, new) or '"inner"' in (old, new) for old, new, _ in repeated):
        return [f"same-kind duplicates and computed or nested keys must stay separate: {repeated!r}"]
    examples = {
        'False': [False],
        'True': [True],
        'None': [None],
        '1.5': [1.5],
        '0b11': [3],
        '2j': [],
        "u'é'": ["é"],
        'r"x"': ["x"],
        'f"{name}"': [],
        "'a\\n'": [],
        'name': [],
    }
    for text, wanted in examples.items():
        root = parse_source(text)
        node = root.named_children[0].named_children[0]
        actual = _literal_key(node, read_numeric_inventory(root))
        if actual != wanted:
            return [f"incorrect static literal evidence for {text!r}: {actual!r}"]
    return []


def probe_unique_inventory():
    mutants = mutate_source('before = 0\nafter = 0\nempty = ""\n')
    same_edit = [row for row in mutants if (row["original"], row["replacement"]) == ("0", "1")]
    if len(same_edit) != 2 or any(row.get("operator_kinds") != ["number_shift", "constant_replace"] for row in same_edit):
        return [f"same edit at two distinct sites must preserve both family names: {same_edit!r}"]
    if any(row["original"] == row["replacement"] for row in mutants):
        return [f"no-change entries must stay outside the candidate inventory: {mutants!r}"]
    source_rows = [
        {"location": "site", "original": "0", "replacement": "1", "change_kind": kind}
        for kind in ("number_shift", "constant_replace", "constant_replace")
    ]
    grouped = _unique_edits(source_rows)
    if len(grouped) != 1 or grouped[0].get("operator_kinds") != ["number_shift", "constant_replace"]:
        return [f"same-kind duplicate evidence must not multiply provenance: {grouped!r}"]
    if "operator_kinds" in source_rows[0]:
        return ["grouping must retain the caller's original raw rows"]
    return []


def probe_published_exports():
    names = honest_test.__all__
    if not names or len(names) != len(set(names)):
        return [f"the public export list is empty or repeats names: {names!r}"]
    missing = [name for name in names if not hasattr(honest_test, name)]
    if missing:
        return [f"published export names must resolve to real objects: {missing!r}"]
    return []


def run():
    failures = []
    for probe in (probe_number_directions, probe_predicate_negation, probe_result_pair,
                  probe_clause_deletion, probe_sibling_keys, probe_unique_inventory, probe_published_exports):
        failures.extend(probe())
    for failure in failures:
        print(f"FAIL operator family: {failure}")
    return int(bool(failures))
