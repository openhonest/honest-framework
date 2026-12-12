# scenario: run_check checks the files under the declarations chosen for them
# inherits: hd=python/honest-check/honest-check-command.hd::run_check -> feature=specs/features/honest-check.feature::run_check checks the files under the declarations chosen for them
"""Check which template fields contribute evidence to the public route check."""

import contextlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from honest_check import run_check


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
    return failures
