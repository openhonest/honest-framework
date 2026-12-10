"""Select a grammar by its case-sensitive path suffix."""

import types


_LANGUAGE_BY_SUFFIX = types.MappingProxyType(
    {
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
)


# inherits: hd=python/honest-parse/honest-parse-language.hd::language_of -> feature=specs/features/honest-parse.feature::language_of publishes the boundaryless chooser through honest_parse -> test=python/honest-parse/conformance/probe_language_of_split_publication.py::probe_language_of_split_publication
# inherits: hd=python/honest-parse/honest-parse-language.hd::language_of -> feature=specs/features/honest-parse.feature::language_of names the grammar a path is read under -> test=python/honest-parse/conformance/probe_language_of.py::probe_language_of
# hd: language_of
def language_of(path: str):
    """The grammar a path is read under, from the closed suffix table. ok(language), or err for a
    suffix the table does not carry. Pure."""
    match = next(filter(lambda item: path.endswith(item[0]), _LANGUAGE_BY_SUFFIX.items()), None)
    outcomes = {
        True: lambda: {
            "err": {
                "is_err": True,
                "code": "unplaceable_extension",
                "message": f"no grammar is declared for the extension of {path!r}; the table carries "
                           f"{', '.join(sorted(_LANGUAGE_BY_SUFFIX))}",
                "category": "client",
                "results": [],
                "detail": {"path": path},
            }
        },
        False: lambda: {"ok": match[1]},
    }
    return outcomes[match is None]()
