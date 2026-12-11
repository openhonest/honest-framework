# scenario: check_owned_roles checks adopted and reached packages
# inherits: hd=python/honest-check/honest-check.hd::check_owned_roles -> feature=specs/features/honest-check.feature::check_owned_roles checks adopted and reached packages
"""A visible edge adopts its destination without adopting the rest of the corpus."""

from honest_check.context import build_context
from honest_check.crossing import check_owned_roles


def probe_check_owned_roles():
    contexts = []
    for name, raw in (
        ("left", b"from right import reached\n@helper\ndef live(): return reached()\n"),
        ("right", b"def reached(): return 1\ndef spare(): return 2\n"),
        ("unused", b"def ignored(): return 3\n"),
    ):
        path = f"/{name}.py"
        context = build_context(raw, path, {})
        context["role_source"] = {"package": name, "module": name, "source": path}
        context["role_cards"] = {}
        contexts.append(context)
    actual = [(finding["rule_id"], finding["source_location"]) for finding in check_owned_roles(contexts)]
    expected = [("HC-R001", "/right.py:2:1")]
    failures = [] if actual == expected else [f"adoption: expected {expected!r}, got {actual!r}"]
    duplicate_contexts = []
    for name in ("first", "second"):
        path = f"/duplicate/{name}.py"
        ctx = build_context(b"def shared(): return 1\n@helper\ndef activate(): return 2\n", path, {})
        ctx["role_source"] = {"package": "duplicate", "module": name, "source": path}
        ctx["role_cards"] = {0: ("shared", {"name": "shared", "invokes": []})}
        duplicate_contexts.append(ctx)
    findings = [finding["source_location"] for finding in check_owned_roles(duplicate_contexts)]
    if findings != ["/duplicate/first.py:1:1", "/duplicate/second.py:1:1"]:
        failures.append(f"ambiguous declaration roots: {findings!r}")
    return failures
