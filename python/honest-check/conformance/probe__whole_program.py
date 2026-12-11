# scenario: _whole_program
# inherits: hd=python/honest-check/honest-check-command.hd::_whole_program -> feature=specs/features/honest-check.feature::_whole_program
"""Check the ordered whole-program findings from prepared code and raw assets."""

from inspect import signature

from honest_check import orchestrate
from honest_check.context import assemble_context, grammar_for_path, read_parsed_tree, root_of
from honest_check.crossing import empty_rule_config


def probe__whole_program() -> list[str]:
    """Exercise both TypeScript suffixes, raw assets, and excluded PHP evidence."""
    check = orchestrate._whole_program
    parameters = tuple(signature(check).parameters)
    match parameters != ("sources", "contexts", "format_vocabulary", "seam_evidence"):
        case True:
            return [f"_whole_program: expected (sources, contexts, format_vocabulary, seam_evidence), got {signature(check)}"]

    routes = (
        b'def route_table():\n    return [{"method": "GET", "path": "/items/{id}"}]\nbroken =\n'
    )
    button = b'<button hx-post="/items/{{item.id}}" hf-format="bogus">Save</button>\n'
    template = b'<a class="card" hx-get="/items/{{item.id}}">Item</a>' + button
    entry = b"def run(kind): return handlers[kind]\n"
    work = (
        b'# caf\xc3\xa9\ndef picked(): pass\ndef stranded(): pass\n'
        b'handlers = {"only": picked, "literal": 1}\nunused = {"x": stranded}\nbroken =\n'
    )
    provider = b"register_auth_provider(provider)\nbroken =\n"
    links = (
        b'# caf\xc3\xa9\n@link(authorizes=True)\ndef clean(actor): return actor\n'
        b'@link(authorizes=True)\ndef gated(request): return "actor"\n'
        b'@link(authorizes=False)\ndef ordinary(request): return request\nbroken =\n'
    )
    # Give the composed fixture role roots while preserving the approved orphan anchor.
    fixtures = [
        ("routes.ts", b"@helper\n" + routes, "python", True),
        ("pages/item.htm", template, "html", False),
        ("assets/card.css", b".card { color: black; }\n", "css", False),
        ("pkg/root.py", b"@helper\n" + entry, "python", False),
        ("pkg/work.py", work, "python", True),
        ("svc/provider.tsx", provider, "python", True),
        ("svc/links.py", links, "python", True),
        ("pages/item.html", button, "html", False),
        ("routes.php", b"<?php function route_table() { return []; }\n", "php", False),
        ("a/links.py", links, "python", True),
        ("pkg/entry.py", entry, "python", False),
    ]
    sources = {}
    contexts = {}
    for path, raw, expected_grammar, recovered in fixtures:
        grammar = grammar_for_path(path)
        match grammar != expected_grammar:
            case True:
                return [f"{path}: expected grammar {expected_grammar!r}, got {grammar!r}"]
        parsed = read_parsed_tree(raw, grammar)
        match parsed:
            case {"err": failure}:
                return [f"{path}: expected a {grammar} tree, got {failure!r}"]
        root = root_of(parsed)
        match root.has_error != recovered:
            case True:
                return [f"{path}: expected has_error={recovered}, got {root.has_error}"]
        sources[path] = {"path": path, "text": raw}
        contexts[path] = assemble_context(root, raw, path, empty_rule_config())

    missing_post = {
        "rule_id": "HC-REF001",
        "severity": "error",
        "source_location": "pages/item.htm",
        "message": "template action targets POST '/items/{{item.id}}', which no route mounts",
        "context": "",
        "fixable": False,
    }
    bad_format = {
        "rule_id": "HC-REF004",
        "severity": "error",
        "source_location": "pages/item.htm",
        "message": "attribute hf-format='bogus' names no member of the declared format vocabulary",
        "context": "",
        "fixable": False,
    }
    orphan = {
        "rule_id": "HC-R001",
        "severity": "error",
        "source_location": "pkg/work.py:3:1",
        "message": "orphan function: no role, not reachable",
        "context": "def stranded(): pass",
        "fixable": False,
    }
    untrusted_actor = {
        "rule_id": "HC-A002",
        "severity": "error",
        "source_location": "svc/links.py:5:1",
        "message": "actor trusted from request input instead of the boundary",
        "context": 'def gated(request): return "actor"',
        "fixable": False,
    }
    missing_provider = {
        "rule_id": "HC-A001",
        "severity": "warning",
        "source_location": "svc/links.py:3:1",
        "message": "no AuthProvider registered; actor-using operations are unverifiable",
        "context": "def clean(actor): return actor",
        "fixable": False,
    }
    vocabulary = {"hf-format": ["currency"]}
    combined_paths = (
        "routes.ts", "pages/item.htm", "assets/card.css", "pkg/root.py",
        "pkg/work.py", "svc/provider.tsx", "svc/links.py",
    )
    role_paths = ("pkg/entry.py", "pkg/work.py")
    link_paths = ("svc/links.py", "a/links.py")
    cases = [
        (
            "combined", combined_paths,
            ("routes.ts", "pkg/root.py", "pkg/work.py", "svc/provider.tsx", "svc/links.py"),
            vocabulary,
            [missing_post, bad_format, orphan, untrusted_actor],
        ),
        (
            "raw html and excluded PHP", ("pages/item.html", "routes.php"),
            ("routes.php",), vocabulary,
            [{**bad_format, "source_location": "pages/item.html"}],
        ),
        (
            "existing contexts in discovery order", ("svc/provider.tsx", *link_paths),
            link_paths, None, [missing_provider],
        ),
        ("absent role declaration", role_paths, role_paths, None, []),
    ]
    failures = []
    for label, raw_paths, context_paths, formats, expected in cases:
        observed = check(
            [sources[path] for path in raw_paths],
            [contexts[path] for path in context_paths],
            formats,
        )
        match observed != expected:
            case True:
                failures.append(f"_whole_program {label}: expected {expected!r}, got {observed!r}")
    return failures
