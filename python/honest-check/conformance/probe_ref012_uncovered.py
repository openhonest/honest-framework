# scenario: _ref012_one emits one error with the supplied path and wording
# inherits: hd=python/honest-check/honest-check.hd::_ref012_one -> feature=specs/features/honest-check.feature::_ref012_one emits one error with the supplied path and wording
"""Check the diagnostic for an uncovered workspace dependency."""

import re
from itertools import compress

from honest_check.seams import _ref012_one


def probe_ref012_uncovered() -> list[str]:
    """Require one complete error naming the dependency and ending with the supplied wording."""
    dependency = "data"
    path = "packages/app/app.hd"
    wording = "Add coupling evidence."
    actual = _ref012_one(dependency, {"other"}, ["data", "other"], path, wording)
    match actual:
        case list([diagnostic]):
            pass
        case _:
            return [f"_ref012_one: expected a list with exactly one diagnostic, got {actual!r}"]

    match diagnostic:
        case {
            "rule_id": "HC-REF012",
            "severity": "error",
            "source_location": "packages/app/app.hd",
            "context": "",
            "fixable": False,
            "message": str(message),
            **extra,
        }:
            names_dependency = re.search(rf"\b{re.escape(dependency)}\b", message)
            failures = (
                f"_ref012_one: unexpected diagnostic fields {extra!r}",
                f"_ref012_one: expected message naming {dependency!r} and ending "
                f"with {wording!r}, got {message!r}",
            )
            return list(compress(failures, (bool(extra), not (names_dependency and message.endswith(wording)))))
    return [f"_ref012_one: expected an HC-REF012 error at {path!r} with empty context and fixable=False, got {diagnostic!r}"]
