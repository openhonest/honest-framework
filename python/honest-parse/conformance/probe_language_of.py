# scenario: language_of names the grammar a path is read under
# inherits: hd=python/honest-parse/honest-parse-language.hd::language_of -> feature=specs/features/honest-parse.feature::language_of names the grammar a path is read under
"""Check the grammar for each declared suffix and refusal of unmatched paths."""

from itertools import compress

from honest_parse import _LANGUAGES, language_of


def probe_language_of() -> list[str]:
    bad = []
    expected = {
        "app.py": "python", "a/b/mod.py": "python",
        "x.js": "javascript", "x.mjs": "javascript", "x.cjs": "javascript",
        "x.rb": "ruby", "x.php": "php", "x.go": "go", "x.ex": "elixir", "x.exs": "elixir",
        "x.html": "html", "x.htm": "html", "x.jinja": "jinja", "x.j2": "jinja",
        "x.css": "css", "x.hd": "hd",
    }
    answers = {path: language_of(path) for path in expected}
    for path, language in expected.items():
        answer = answers[path]
        chosen = list(compress(answer.values(), (key == "ok" for key in answer)))
        bad.extend(compress(
            [f"language_of({path!r}) must answer {language!r}: {answer}"],
            [chosen != [language]],
        ))

    # Every grammar the module carries must be reachable by extension.
    reachable = {answer["ok"] for answer in compress(
        answers.values(), ("ok" in answer for answer in answers.values())
    )}
    unreachable = sorted(set(_LANGUAGES) - reachable)
    bad.extend(compress(
        [f"every grammar must be reachable by some extension; these are not: {unreachable}"],
        [bool(unreachable)],
    ))

    for path in ("x.rs", "x", "x.", "x.PY.txt", ""):
        answer = language_of(path)
        bad.extend(compress(
            [f"an extension the table does not carry must be a named failure: {path!r} -> {answer}"],
            ["err" not in answer],
        ))
        for fault in compress(answer.values(), (key == "err" for key in answer)):
            code = fault["code"]
            bad.extend(compress(
                [f"language_of({path!r}) must return err.code 'unplaceable_extension': {code!r}"],
                [code != "unplaceable_extension"],
            ))
            message = fault["message"]
            bad.extend(compress(
                [f"the failure must say what it could not place: {message}"],
                ["extension" not in message],
            ))
    return bad
