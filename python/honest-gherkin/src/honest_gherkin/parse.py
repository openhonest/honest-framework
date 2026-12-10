"""The parse contract (sections 3, 3.1): source text in, a Result out, no I/O.

`parse_feature` reads the lines one at a time, folding an immutable state forward. Each line is
sorted into exactly one line kind by an ordered table (first match wins — a `#` line is a comment
even if it begins with "Feature"); a second table maps line kind to a pure handler that returns
the new state. No `if/elif` ladder on keywords: both the sorting and the handling are table
lookups. A malformed feature returns `err(StepFault bad_feature_syntax)`, never a raised exception.
"""

from functools import partial

from honest_type import err, ok

from honest_gherkin.ir import STEP_KINDS, step_fault


# inherits: hd=python/honest-gherkin/honest-gherkin.hd::_is_blank -> feature=specs/features/honest-gherkin.feature::_is_blank classifies the blank line kind -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_parse
# hd: _is_blank
def _is_blank(line):
    return line.strip() == ""


# inherits: hd=python/honest-gherkin/honest-gherkin.hd::_starts_with -> feature=specs/features/honest-gherkin.feature::_starts_with classifies the keyword line kinds -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_parse
# hd: _starts_with
def _starts_with(prefix, line):
    """True when a line, stripped, begins with a literal prefix. One predicate parameterized by
    the prefix, so comment, tag, feature and scenario are one function applied four ways rather
    than four copies of the same body."""
    return line.strip().startswith(prefix)


# inherits: hd=python/honest-gherkin/honest-gherkin.hd::_is_step -> feature=specs/features/honest-gherkin.feature::_is_step classifies the step line kind -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_parse
# hd: _is_step
def _is_step(line):
    return line.strip().partition(" ")[0].lower() in STEP_KINDS


# Ordered classification table — first match wins; order is significant (comment before feature).
# The four prefix kinds share one predicate, _starts_with, closed over their prefix with partial.
_LINE_KINDS = (
    ("blank", _is_blank),
    ("comment", partial(_starts_with, "#")),
    ("tag", partial(_starts_with, "@")),
    ("feature", partial(_starts_with, "Feature:")),
    ("scenario", partial(_starts_with, "Scenario:")),
    ("step", _is_step),
)


# inherits: hd=python/honest-gherkin/honest-gherkin.hd::_classify -> feature=specs/features/honest-gherkin.feature::_classify sorts one source line into exactly one line kind -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_parse
# hd: _classify
def _classify(line):
    matched = filter(lambda row: row[1](line), _LINE_KINDS)
    return next((kind for kind, _ in matched), "description")


# inherits: hd=python/honest-gherkin/honest-gherkin.hd::_flush -> feature=specs/features/honest-gherkin.feature::_flush moves the scenario under construction into the completed list -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_parse
# hd: _flush
def _flush(state):
    """Move the scenario under construction into the completed list, if there is one."""
    match state["current"]:
        case None:
            return state
    return {**state, "scenarios": [*state["scenarios"], state["current"]], "current": None}


# inherits: hd=python/honest-gherkin/honest-gherkin.hd::_on_ignore -> feature=specs/features/honest-gherkin.feature::_on_ignore handles the blank and comment line kinds -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_parse
# hd: _on_ignore
def _on_ignore(state, line, n):
    return state


# inherits: hd=python/honest-gherkin/honest-gherkin.hd::_on_tag -> feature=specs/features/honest-gherkin.feature::_on_tag handles the tag line kind -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_parse
# hd: _on_tag
def _on_tag(state, line, n):
    return {**state, "pending_tags": [*state["pending_tags"], *filter(lambda tag: tag.startswith("@"), line.split())]}


# inherits: hd=python/honest-gherkin/honest-gherkin.hd::_on_feature -> feature=specs/features/honest-gherkin.feature::_on_feature handles the feature line kind -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_parse
# hd: _on_feature
def _on_feature(state, line, n):
    return {**state, "name": line.strip()[len("Feature:"):].strip(), "in_header": True}


# inherits: hd=python/honest-gherkin/honest-gherkin.hd::_on_scenario -> feature=specs/features/honest-gherkin.feature::_on_scenario handles the scenario line kind -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_parse
# hd: _on_scenario
def _on_scenario(state, line, n):
    state = _flush(state)
    name = line.strip()[len("Scenario:"):].strip()
    errors = state["errors"]
    match name:
        case "":
            errors = [*errors, step_fault("bad_feature_syntax", f"line {n}: scenario has no name", step_text=line.strip())]
    current = {"name": name, "steps": [], "tags": state["pending_tags"], "source_line": n}
    return {**state, "current": current, "pending_tags": [], "in_header": False, "last_resolved_kind": "", "errors": errors}


# inherits: hd=python/honest-gherkin/honest-gherkin.hd::_on_step -> feature=specs/features/honest-gherkin.feature::_on_step handles the step line kind -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_parse
# hd: _on_step
def _on_step(state, line, n):
    match state["current"]:
        case None:
            return {**state, "errors": [*state["errors"], step_fault("bad_feature_syntax", f"line {n}: step outside a scenario", step_text=line.strip())]}
    keyword, _, text = line.strip().partition(" ")
    kind = keyword.lower()
    match kind:
        case "given" | "when" | "then":
            resolved = kind
        case _:
            resolved = state["last_resolved_kind"]
    step = {"kind": kind, "resolved_kind": resolved, "text": text.strip(), "source_line": n}
    current = {**state["current"], "steps": [*state["current"]["steps"], step]}
    return {**state, "current": current, "last_resolved_kind": resolved}


# inherits: hd=python/honest-gherkin/honest-gherkin.hd::_on_description -> feature=specs/features/honest-gherkin.feature::_on_description handles the description line kind -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_parse
# hd: _on_description
def _on_description(state, line, n):
    match state["in_header"]:
        case True:
            return {**state, "description_lines": [*state["description_lines"], line.strip()]}
    return {**state, "errors": [*state["errors"], step_fault("bad_feature_syntax", f"line {n}: unexpected text outside a scenario", step_text=line.strip())]}


_HANDLERS = {
    "blank": _on_ignore,
    "comment": _on_ignore,
    "tag": _on_tag,
    "feature": _on_feature,
    "scenario": _on_scenario,
    "step": _on_step,
    "description": _on_description,
}


# inherits: hd=python/honest-gherkin/honest-gherkin.hd::parse_feature -> feature=specs/features/honest-gherkin.feature::parse_feature parses one feature file's text into a ParsedFeature -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_parse
# hd: parse_feature
def parse_feature(source, source_path):
    """Parse Gherkin source into a Feature (sections 3, 3.1). Pure. Returns ok(Feature), or
    err(StepFault code='bad_feature_syntax') with the first structural error."""
    state = {
        "name": "",
        "description_lines": [],
        "scenarios": [],
        "pending_tags": [],
        "current": None,
        "in_header": True,
        "errors": [],
    }
    for line_no, line in enumerate(source.splitlines(), start=1):
        state = _HANDLERS[_classify(line)](state, line, line_no)
    state = _flush(state)
    match state["name"]:
        case "":
            state = {**state, "errors": [*state["errors"], step_fault("bad_feature_syntax", "no Feature declared")]}
    match state["errors"]:
        case [first, *_]:
            return err(first)
    feature = {
        "name": state["name"],
        "description": " ".join(state["description_lines"]),
        "scenarios": state["scenarios"],
        "background_steps": [],
        "source_path": source_path,
    }
    return ok(feature)
