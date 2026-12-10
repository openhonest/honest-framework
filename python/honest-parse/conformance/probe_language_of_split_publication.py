# scenario: language_of publishes the boundaryless chooser through honest_parse
# inherits: hd=python/honest-parse/honest-parse-language.hd::language_of -> feature=specs/features/honest-parse.feature::language_of publishes the boundaryless chooser through honest_parse
"""Verify the direct package export and the chooser's exact suffix contract."""

from itertools import compress

from honest_parse import language_of
from honest_parse._language import language_of as owned_language_of


def probe_language_of_split_publication():
    """Return publication and exact result mismatches."""
    failures = list(compress(
        (
            "honest_parse.language_of must be the private owner's callable",
            "language_of must be defined in honest_parse._language",
        ),
        (
            language_of is not owned_language_of,
            owned_language_of.__module__ != "honest_parse._language",
        ),
    ))

    suffixes = {
        ".py": "python",
        ".js": "javascript",
        ".mjs": "javascript",
        ".cjs": "javascript",
        ".rb": "ruby",
        ".php": "php",
        ".go": "go",
        ".ex": "elixir",
        ".exs": "elixir",
        ".html": "html",
        ".htm": "html",
        ".jinja": "jinja",
        ".j2": "jinja",
        ".css": "css",
        ".hd": "hd",
    }
    cases = [
        (path, {"ok": grammar})
        for suffix, grammar in suffixes.items()
        for path in (suffix, f"dir.py/source.test{suffix}")
    ]

    supported = ".cjs, .css, .ex, .exs, .go, .hd, .htm, .html, .j2, .jinja, .js, .mjs, .php, .py, .rb"
    unsupported = ("", "README", "dir.py/source", "dir/../a.rs", "dir/a.py.bak", "dir/a.py ", "dir/a.py/")
    uppercase = tuple(f"dir/source{suffix.upper()}" for suffix in suffixes)
    for path in (*unsupported, *uppercase):
        cases.append((path, {
            "err": {
                "is_err": True,
                "code": "unplaceable_extension",
                "message": f"no grammar is declared for the extension of {path!r}; the table carries {supported}",
                "category": "client",
                "results": [],
                "detail": {"path": path},
            },
        }))

    results = [(path, expected, language_of(path)) for path, expected in cases]
    failures.extend(compress(
        (f"language_of({path!r}) must return {expected!r}, got {observed!r}"
         for path, expected, observed in results),
        (observed != expected for _, expected, observed in results),
    ))
    return failures
