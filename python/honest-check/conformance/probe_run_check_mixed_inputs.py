# scenario: run_check runs in base mode
# inherits: hd=python/honest-check/honest-check-command.hd::run_check -> feature=specs/features/honest-check.feature::run_check runs in base mode
"""Check the configured mixed-input base-mode report and the HTML/PHP control."""

from contextlib import chdir, redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from honest_check.orchestrate import run_check

_FILES = (
    (
        "routes.ts",
        b'@helper\ndef route_table():\n'
        b'    return [{"method": "GET", "path": "/items/{id}"}]\nbroken =\n',
    ),
    (
        "pages/item.htm",
        b'<a class="card" hx-get="/items/{{item.id}}">Item</a>'
        b'<button hx-post="/items/{{item.id}}" hf-format="bogus">Save</button>\n',
    ),
    ('assets/card.css', b'.card { color: black; }\n'),
    ('pkg/root.py', b'@helper\ndef run(kind): return handlers[kind]\n'),
    (
        "pkg/work.py",
        b'# caf\xc3\xa9\ndef picked(): pass\ndef stranded(): pass\n'
        b'handlers = {"only": picked, "literal": 1}\nunused = {"x": stranded}\nbroken =\n',
    ),
    ('svc/provider.tsx', b'register_auth_provider(provider)\nbroken =\n'),
    (
        "svc/links.py",
        b'# caf\xc3\xa9\n@link(authorizes=True)\ndef clean(actor): return actor\n'
        b'@link(authorizes=True)\ndef gated(request): return "actor"\n'
        b'@link(authorizes=False)\ndef ordinary(request): return request\nbroken =\n',
    ),
    ('pages/item.html',
     b'<button hx-post="/items/{{item.id}}" hf-format="bogus">Save</button>\n'),
    ('routes.php', b'<?php function route_table() { return []; }\n'),
)
_FLAGS = [
    "--format", "json", "--severity", "error",
    "--rule", "HC-REF001", "--rule", "HC-REF004",
    "--rule", "HC-R001", "--rule", "HC-A002",
]
_DIAGNOSTICS = [
    {
        'file': 'pages/item.htm',
        'line': None,
        'col': None,
        'rule': 'HC-REF001',
        'severity': 'error',
        'message': "template action targets POST '/items/{{item.id}}', which no route mounts",
        'context': '',
        'fixable': False,
    },
    {
        'file': 'pages/item.htm',
        'line': None,
        'col': None,
        'rule': 'HC-REF004',
        'severity': 'error',
        'message': "attribute hf-format='bogus' names no member of the declared format vocabulary",
        'context': '',
        'fixable': False,
    },
    {
        'file': 'pkg/work.py',
        'line': 3,
        'col': 1,
        'rule': 'HC-R001',
        'severity': 'error',
        'message': 'orphan function: no role, not reachable',
        'context': 'def stranded(): pass',
        'fixable': False,
    },
    {
        'file': 'svc/links.py',
        'line': 5,
        'col': 1,
        'rule': 'HC-A002',
        'severity': 'error',
        'message': 'actor trusted from request input instead of the boundary',
        'context': 'def gated(request): return "actor"',
        'fixable': False,
    },
]
_CASES = [
    (
        "mixed inputs",
        [
            "routes.ts", "pages/item.htm", "assets/card.css", "pkg/root.py",
            "pkg/work.py", "svc/provider.tsx", "svc/links.py",
        ],
        _DIAGNOSTICS,
    ),
    ("HTML/PHP control", ["pages/item.html", "routes.php"],
     [{**_DIAGNOSTICS[1], "file": "pages/item.html"}]),
]


def probe_run_check_mixed_inputs() -> list[str]:
    """Run both commands in the same project and check status, stderr and JSON."""
    failures = []
    with TemporaryDirectory() as directory, chdir(directory):
        Path("honest-check.toml").write_bytes(
            b'[check]\nadoption = "Declared"\nformat_manifest = "manifest.json"\n'
        )
        Path("manifest.json").write_bytes(b'{"hf-format":["currency"]}\n')
        for name, raw in _FILES:
            path = Path(name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)

        for label, paths, diagnostics in _CASES:
            stdout, stderr = StringIO(), StringIO()
            with redirect_stdout(stdout), redirect_stderr(stderr):
                status = run_check([*paths, *_FLAGS])

            match type(status) is str and status == "1":  # honest: ignore HC-P005: assert the direct return type
                case False:
                    failures.append(f"{label}: expected string status '1', got {status!r}")
            output = stderr.getvalue()
            match output != "":
                case True:
                    failures.append(f"{label}: expected empty stderr, got {output!r}")

            try:  # honest: ignore HC-P002: report malformed CLI output as a probe failure
                report = json.loads(stdout.getvalue())
                summary = [report["summary"][key] for key in ("errors", "warnings", "infos")]
                actual = report["diagnostics"]
            except (ValueError, KeyError, TypeError):
                failures.append(f"{label}: invalid JSON report: {stdout.getvalue()!r}")
                continue

            expected_summary = [len(diagnostics), 0, 0]
            match json.dumps(summary) == json.dumps(expected_summary):
                case False:
                    failures.append(
                        f"{label}: expected errors/warnings/infos {expected_summary!r}, got {summary!r}"
                    )
            match json.dumps(actual, sort_keys=True) == json.dumps(diagnostics, sort_keys=True):
                case False:
                    failures.append(f"{label}: expected diagnostics {diagnostics!r}, got {actual!r}")
    return failures
