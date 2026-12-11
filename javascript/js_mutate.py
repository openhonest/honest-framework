"""JavaScript mutation gate (section 9.6) — the JavaScript counterpart of python/mutate.py.

Enumerate the mutants of a JavaScript source over the shared tree-sitter grammar, and for each mutant
run the package's Node test suite: a mutant the suite still passes is a survivor. Report adequacy —
caught + set_aside == total, zero undeclared. The JavaScript gate retains its existing
function-qualified labels so its reviewed set-aside records keep their meaning.

Operators mirror the section 9.6 set for JavaScript node shapes: comparison swap, logical swap and
`!` removal, number shift, constant emptying, object-key swap, statement removal, and else-arm
removal. Result-swap (ok/err) and membership (in) are honest-type / Python constructs and do not
apply to vanilla JavaScript. A timeout stops the entire test process group and records an
undecided outcome. This is the mutation boundary, so it is not itself linted.

  cd python && uv run python ../javascript/js_mutate.py <src-file.js>
"""

import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

from honest_parse import parse, walk
from js_function_points import node_text

_PER_MUTANT_TIMEOUT = 30

_COMPARISON_SWAP = {"<": "<=", "<=": "<", ">": ">=", ">=": ">", "===": "!==", "!==": "===", "==": "!=", "!=": "=="}
_LOGICAL_SWAP = {"&&": "||", "||": "&&"}
_NAMED_FUNCTIONS = {"function_declaration", "generator_function_declaration", "method_definition"}


def _edit(source, start, end, replacement):
    return source[:start] + replacement + source[end:]


def _mutant(operator, label, source, start, end, replacement):
    return {"operator": operator, "label": label, "source": _edit(source, start, end, replacement).decode("utf-8")}


def _binary_operator_swaps(tree, source):
    mutants = []
    for node in walk(tree.root_node):
        if node.type != "binary_expression":
            continue
        op = node.child_by_field_name("operator")
        text = node_text(op, source)
        if text in _COMPARISON_SWAP:
            mutants.append(_mutant("comparison_swap", f"{text}->{_COMPARISON_SWAP[text]}@{op.start_byte}", source, op.start_byte, op.end_byte, _COMPARISON_SWAP[text].encode("utf-8")))
        elif text in _LOGICAL_SWAP:
            mutants.append(_mutant("condition_flip", f"{text}->{_LOGICAL_SWAP[text]}@{op.start_byte}", source, op.start_byte, op.end_byte, _LOGICAL_SWAP[text].encode("utf-8")))
    return mutants


def _not_removals(tree, source):
    mutants = []
    for node in walk(tree.root_node):
        if node.type == "unary_expression" and node_text(node.child_by_field_name("operator"), source) == "!":
            argument = node.child_by_field_name("argument")
            mutants.append(_mutant("condition_flip", f"drop-not@{node.start_byte}", source, node.start_byte, node.end_byte, node_text(argument, source).encode("utf-8")))
    return mutants


def _number_shifts(tree, source):
    mutants = []
    for node in walk(tree.root_node):
        if node.type != "number":
            continue
        text = node_text(node, source)
        if "." in text or ("e" in text.lower() and not text.lower().startswith("0x")):
            value = float(text)
        else:
            value = int(text, 0)
        for shift in (1, -1):
            mutants.append(_mutant("number_shift", f"{value}->{value + shift}@{node.start_byte}", source, node.start_byte, node.end_byte, str(value + shift).encode("utf-8")))
    return mutants


def _constant_empties(tree, source):
    mutants = []
    for node in walk(tree.root_node):
        if node.type != "string":
            continue
        if node.end_byte - node.start_byte <= 2:
            continue  # already empty ("" / '')
        quote = node_text(node, source)[0]
        mutants.append(_mutant("constant_replace", f"string->empty@{node.start_byte}", source, node.start_byte, node.end_byte, f"{quote}{quote}".encode("utf-8")))
    return mutants


def _object_key_swaps(tree, source):
    mutants = []
    for node in walk(tree.root_node):
        if node.type != "object":
            continue
        pairs = [child for child in node.named_children if child.type == "pair"]
        if len(pairs) < 2:
            continue
        keys = [pair.child_by_field_name("key") for pair in pairs]
        for index, key in enumerate(keys):
            replacement = keys[(index + 1) % len(keys)]
            new_text = node_text(replacement, source)
            if new_text == node_text(key, source):
                continue
            mutants.append(_mutant("dict_key_swap", f"key->{new_text}@{key.start_byte}", source, key.start_byte, key.end_byte, new_text.encode("utf-8")))
    return mutants


def _statement_removals(tree, source):
    mutants = []
    for node in walk(tree.root_node):
        if node.type not in ("statement_block", "program"):
            continue
        for statement in [child for child in node.named_children if child.type != "comment"]:
            mutants.append(_mutant("line_removal", f"remove@{statement.start_byte}", source, statement.start_byte, statement.end_byte, b""))
    return mutants


def _else_removals(tree, source):
    mutants = []
    for node in walk(tree.root_node):
        if node.type != "if_statement":
            continue
        alternative = node.child_by_field_name("alternative")
        if alternative is not None:
            mutants.append(_mutant("branch_arm_removal", f"drop-else@{alternative.start_byte}", source, alternative.start_byte, alternative.end_byte, b""))
    return mutants


_OPERATORS = (_binary_operator_swaps, _not_removals, _number_shifts, _constant_empties, _object_key_swaps, _statement_removals, _else_removals)


def _stabilize_labels(mutants, source, tree, source_bytes):
    lines = source.splitlines()
    sites = []
    for mutant in mutants:
        change, _, offset = mutant["label"].rpartition("@")
        position = int(offset)
        line = lines[source_bytes[:position].count(b"\n")].strip()
        sites.append((f"{change}@{line}", position))

    totals = Counter(base for base, _ in sites)
    counts = Counter()
    functions = [node for node in walk(tree.root_node) if node.type in _NAMED_FUNCTIONS]
    stabilized = []
    for mutant, (base, position) in zip(mutants, sites):
        key = base
        if totals[base] > 1:
            owner = next(
                (node for node in reversed(functions) if node.start_byte <= position < node.end_byte),
                None,
            )
            name = node_text(owner.child_by_field_name("name"), source_bytes) if owner is not None else "<module>"
            key = f"{base}@{name}"
        index = counts[key]
        counts[key] += 1
        stabilized.append({**mutant, "label": key if index == 0 else f"{key}#{index}"})
    return stabilized


def enumerate_js_mutants(source):
    source_bytes = source.encode("utf-8")
    tree = parse(source_bytes, "javascript")
    mutants = []
    for operator in _OPERATORS:
        mutants.extend(operator(tree, source_bytes))
    return _stabilize_labels(mutants, source, tree, source_bytes)


def _suite_outcome(pkg):
    """Observe Node's test result without leaving its workers behind on a timeout."""
    with subprocess.Popen(
        ["node", "--test"],
        cwd=pkg,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
    ) as process:
        try:
            process.communicate(timeout=_PER_MUTANT_TIMEOUT)
        except BaseException as failure:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass  # The owned group exited while the interrupted run was being cleaned up.
            process.communicate()
            if isinstance(failure, subprocess.TimeoutExpired):
                return "timeout"
            raise
        if process.returncode < 0:
            return f"signal {-process.returncode}"
        return "survived" if process.returncode == 0 else "caught"


def _set_aside(pkg, relpath):
    path = pkg / "conformance" / "mutants_setaside.json"
    entries = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    return {label[len(relpath) + 1:] for label in entries if label.startswith(relpath + ":")}


def run(src_file):
    src_path = Path(src_file).resolve()
    pkg = src_path.parent.parent
    relpath = src_path.name
    original = src_path.read_text(encoding="utf-8")

    baseline = _suite_outcome(pkg)
    if baseline != "survived":
        print(f"js-mutate: {relpath} — the unmutated test suite did not pass ({baseline}).", file=sys.stderr)
        return 1

    mutants = enumerate_js_mutants(original)
    survivors = []
    undecided = []
    # Mutate a copy of the package, never the working tree. Writing the mutant into the real source and
    # restoring it in a `finally` looks safe and is not: a timeout kills the run with SIGTERM, which skips
    # `finally` entirely and leaves a mutant sitting in the source. That silently corrupts the repo — a
    # deleted export, a swapped dict key — and the damage outlives the run that caused it. The Python
    # runner avoids this by serving mutated source from memory through an import hook; node imports from
    # disk, so the equivalent is to give it a disposable disk to import from.
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / pkg.name
        shutil.copytree(pkg, work)
        work_src = work / "src" / relpath
        for mutant in mutants:
            work_src.write_text(mutant["source"], encoding="utf-8")
            outcome = _suite_outcome(work)
            if outcome == "survived":
                survivors.append(mutant)
            elif outcome != "caught":
                undecided.append((mutant, outcome))

    reviewed = _set_aside(pkg, relpath)
    undeclared = [mutant for mutant in survivors if mutant["label"] not in reviewed]
    caught = len(mutants) - len(survivors) - len(undecided)
    set_aside = len(survivors) - len(undeclared)
    print(f"js-mutate: {relpath} — {caught} caught, {set_aside} set aside, {len(undeclared)} undeclared, {len(undecided)} undecided of {len(mutants)} mutants")
    for survivor in undeclared:
        print(f"  SURVIVED  {survivor['operator']}  {survivor['label']}")
    for mutant, outcome in undecided:
        print(f"  UNDECIDED  {mutant['operator']}  {mutant['label']} ({outcome})")
    if not undeclared and not undecided:
        print("js-mutate: every mutant is caught or declared equivalent — the suite is mutation-adequate.")
        return 0
    print("js-mutate: resolve undeclared survivors and undecided runs before accepting the mutation gate.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(run(sys.argv[1]))
