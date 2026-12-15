"""Exercise the public reader and validator on independent incoming alternatives."""

from honest_design import ir, read_hd, validate


_SOURCE = """module paths
  note "Field provenance fixture"
  layer foundation
  layer other
  version "first"
  version "last"
  inputs = { "HTTP:given" }
  type Page = { title: any
    html: str
    optional: str | NOTHING
    absent: str | Absent }
  type Query = { term: str }
  boundary_in fn receive : () -> Page side_effect reads "HTTP:given" invokes render note "Receive a complete page"
  reader fn read_faultable : () -> Page | Fault side_effect reads "HTTP:given" note "Read a page or fail"
  reader fn read_choice : () -> Page | Query side_effect reads "HTTP:given" note "Read one of two record types"
  reader fn read_full : () -> Page side_effect reads "HTTP:given" note "Read a complete page"
  type Marker = { flag: bool }
  fn flag : () -> Marker note "Produce a single-field record"
  fn only_flag : (marker: Marker) -> bool note "Consume the flag"
  fn compare : (left: Page, right: Page) -> bool note "Compare page requirements"
  fn build : () -> Page note "Produce a page"
  fn query : () -> Query note "Produce a query"
  orchestrator fn render : (page: Page) -> str note "Render the page"
  fn search : (page: Page, query: Query) -> str note "Render just one field"
"""

_PATHS = """
  ordered_path success = [read_full, render]
  ordered_path faultable = [read_faultable, render]
  ordered_path uncertain = [read_choice, render]
  ordered_path boundary = [receive, render]
  ordered_path later = [build fills {title}, render, read_full]
  ordered_path unselected = [render]
  ordered_path projected = [build fills {html}, query whole, search from page.html]
  ordered_path second_input = [build whole, query whole, search from query.term]
  ordered_path other_input = [build fills {html}, search from page.html]
  ordered_path whole = [build whole, render]
  ordered_path exact_fields = [flag fills {flag}, only_flag]
  ordered_path duplicate_record = [build fills {title}, compare]
  ordered_path complete = [build fills {html}, build fills {title}, render]
"""


def probe_ordered_paths():
    legacy = read_hd(_SOURCE)
    if "err" in legacy:
        return [f"Legacy source failed to parse: {legacy}"]
    legacy_module = legacy["ok"]["modules"][0]
    legacy_faults = validate(legacy_module)
    if (legacy_faults or "ordered_paths" in legacy_module
            or legacy_module["layer"] != "foundation" or legacy_module["version"] != "first"):
        return [f"Legacy declaration changed: {legacy_faults}"]
    document = read_hd(_SOURCE + _PATHS)
    if "err" in document:
        return [f"Ordered alternatives failed to parse: {document}"]
    actual = validate(document["ok"]["modules"][0])
    expected = [
        {"consumer": "render", "record": "Page", "field": "title", "path": "uncertain"},
        {"consumer": "render", "record": "Page", "field": "html", "path": "uncertain"},
        {"consumer": "render", "record": "Page", "field": "html", "path": "later"},
        {"consumer": "render", "record": "Page", "field": "title", "path": "unselected"},
        {"consumer": "render", "record": "Page", "field": "html", "path": "unselected"},
        {"consumer": "search", "record": "Query", "field": "term", "path": "other_input"},
        {"consumer": "compare", "record": "Page", "field": "html", "path": "duplicate_record"},
    ]
    details = [finding["detail"] for finding in actual if finding["code"] == "missing_path_field"]
    messages = [
        f"'{item['consumer']}' requires '{item['record']}.{item['field']}' on ordered path '{item['path']}'."
        for item in expected
    ]
    if details != expected or [finding["message"] for finding in actual] != messages:
        return [f"Expected only {expected}, got {actual}"]
    if any(finding["category"] != "client" for finding in actual):
        return [f"Missing bindings must be client faults: {actual}"]
    return []


_INVALID_PATHS = """
  ordered_path wrong = [missing, query from arg.term, build fills {unknown}, read_full fills {html}, receive fills {html}, plain whole]
  ordered_path invalid_output = [plain fills {html}]
  ordered_path invalid_field = [search from page.unknown]
  ordered_path wrong = [render]
"""


def probe_invalid_ordered_paths():
    source = _SOURCE + '  fn plain : () -> str note "Return a string"\n' + _INVALID_PATHS
    document = read_hd(source)
    if "err" in document:
        return [f"Invalid declarations must parse before validation: {document}"]
    findings = validate(document["ok"]["modules"][0])
    invalid = [
        ("wrong", "missing"), ("wrong", "query"), ("wrong", "build"), ("wrong", "read_full"),
        ("wrong", "receive"), ("wrong", "plain"), ("invalid_output", "plain"), ("invalid_field", "search"),
    ]
    actual = [
        (finding["detail"]["path"], finding["detail"]["function"])
        for finding in findings if finding["code"] == "invalid_ordered_path_step"
    ]
    duplicates = [finding["detail"] for finding in findings if finding["code"] == "duplicate_ordered_path"]
    missing = [finding["detail"]["field"] for finding in findings if finding["code"] == "missing_path_field"]
    if actual != invalid or duplicates != [{"path": "wrong"}] or missing != ["title", "html"] or len(findings) != 11:
        return [f"Invalid steps must supply no field evidence: {findings}"]
    duplicate_messages = [item["message"] for item in findings if item["code"] == "duplicate_ordered_path"]
    if duplicate_messages != ["Ordered path 'wrong' is declared twice."]:
        return [f"The duplicate path diagnostic lost its name: {duplicate_messages}"]
    if any(finding["category"] != "client" for finding in findings):
        return [f"Invalid paths must be client faults: {findings}"]
    return []


def probe_ordered_path_ir():
    shapes = (
        (ir.OrderedPathStep.__required_keys__, {"function", "whole", "bindings", "parameter", "field"}),
        (ir.OrderedPath.__required_keys__, {"name", "steps"}),
        (ir.Module.__optional_keys__, {"ordered_paths"}),
    )
    return [f"Expected annotation fields {expected}, got {actual}" for actual, expected in shapes if actual != expected]
