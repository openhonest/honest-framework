# scenario: run_check checks the files under the declarations chosen for them
# inherits: hd=python/honest-check/honest-check-command.hd::run_check -> feature=specs/features/honest-check.feature::run_check checks the files under the declarations chosen for them
"""Check which template fields contribute evidence to the public route check."""

import contextlib
import io
import json
from itertools import islice
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from honest_check import build_context, crossing, run_check
from honest_parse import parse


_ROUTE = """accepted = vocabulary({"id": {1}, "name": {2}})
@link(accepts=accepted)
def receive(value): return value
pipeline = chain(receive)
def route_table():
    return [{"method": "POST", "path": "/items/{id}", "chain": "pipeline"}]
"""
_CASES = (
    ("object key", "", '{name: "sample"}', []),
    ("comments and quoted keys", "", '{/* static */ "name": "sample"}', []),
    ("custom manifest", 'const selected = {name: {selector: "#name"}};', "{}", []),
    ("computed key", "", "{[key]: 1}", ["unknown names"]),
    ("spread", "", "{...values}", ["unknown names"]),
    ("non-object value", "", "values", ["unknown names"]),
    ("damaged object", "", "{broken:", ["unknown names"]),
    ("non-object manifest", "const selected = 1;", "{}", ["['name']"]),
    ("computed manifest key", "const selected = {[key]: value};", "{}", ["unknown names"]),
)


def probe_cli_route_intake_values():
    failures = []
    with TemporaryDirectory() as directory, contextlib.chdir(directory):
        route = Path("routes.py")
        route.write_text(_ROUTE, encoding="utf-8")
        template = Path("page.html")
        for label, script, values, expected in _CASES:
            template.write_text(
                f'<script>{script}</script><form dx-manifest="selected" '
                f'hx-post="/items/{{{{ id }}}}" hx-vals=\'{values}\'></form>',
                encoding="utf-8",
            )
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                status = run_check([str(route), str(template), "--rule", "HC002", "--format", "json"])
            diagnostics = json.loads(output.getvalue())["diagnostics"]
            messages = [d["message"] for d in diagnostics if d["rule"] == "HC002"]
            if status != ("1" if expected else "0") or len(messages) != len(expected) or any(
                fragment not in message for message, fragment in zip(messages, expected)
            ):
                failures.append(f"{label}: status {status!r}, findings {messages!r}, expected {expected!r}")
        failures.extend(_provider_failures(route, template))
    failures.extend(_get_intake_failures())
    return failures


def probe_template_ancestor_progress():
    template = build_context(b"<form><input name='name'/></form>", "page.html", {})
    field = next(filter(lambda node: node.type == "element" and node.parent.type == "element", template["nodes"]))
    actual = [node.type for node in islice(crossing._node_ancestors(field), 4)]
    expected = ["element", "element", "document"]
    match actual == expected:
        case True:
            return []
        case False:
            return [f"template ancestry: {actual!r}, expected {expected!r}"]


def _get_intake_failures():
    route = build_context(
        b'def route_table():\n'
        b'    return [{"method": "GET", "path": "/items/{id}", "chain": "items"},\n'
        b'            {"method": "GET", "path": "/other/{id}", "chain": "other"}]\n',
        "routes.py",
        {},
    )
    markup = (
        b'<form hx-get="/items/{{ id }}?sort=asc"><input name="name" disabled/></form>'
        b'<form hx-get="/other/{{ id }}"><input name="page"/></form>'
    )
    expected = {
        "items": {"fields": {"id", "sort", "name"}, "dynamic": False},
        "other": {"fields": {"id", "page"}, "dynamic": False},
    }
    failures = []
    ignored = {
        "items": {"fields": {"id"}, "dynamic": False},
        "other": {"fields": {"id"}, "dynamic": False},
    }
    for path, wanted in (("get.html", expected), ("get.htm", expected), ("get.txt", ignored)):
        template = build_context(markup, "get.html", {})
        template["path"] = path
        actual = crossing._route_intake_vocabularies([route], [template])
        match actual != wanted:
            case True:
                failures.append(f"{path}: intake vocabularies {actual!r}, expected {wanted!r}")
    return failures


def _provider_failures(route, template):
    script = b'const selected = {name: {selector: "#name"}};'
    values = b'({name: "sample"})'
    fault = parse(b"", "fixture-unavailable-script-grammar")
    provider = crossing.read_parsed_tree
    cases = (
        (script, """<script>const selected = {name: {selector: "#name"}};</script>
<form dx-manifest="selected" hx-post="/items/{{ id }}"></form>""", "['name']"),
        (values, """<form hx-post="/items/{{ id }}" hx-vals='{name: "sample"}'></form>""", "unknown names"),
    )
    failures = []
    for rejected, markup, fragment in cases:
        calls = []

        def reject_input(source, grammar):
            if (source, grammar) == (rejected, "javascript"):
                calls.append(source)
                return fault
            return provider(source, grammar)

        template.write_text(markup, encoding="utf-8")
        output = io.StringIO()
        with patch.object(crossing, "read_parsed_tree", side_effect=reject_input), contextlib.redirect_stdout(output):
            status = run_check([str(route), str(template), "--rule", "HC002", "--format", "json"])
        diagnostics = json.loads(output.getvalue())["diagnostics"]
        if status != "1" or calls != [rejected] or len(diagnostics) != 1 or fragment not in diagnostics[0]["message"]:
            failures.append(f"{rejected!r}: status {status!r}, provider calls {calls!r}, findings {diagnostics!r}")
    return failures
