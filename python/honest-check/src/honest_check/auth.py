"""The authorization rule sub-core: A001 and A002 over authorizing links."""

from honest_parse import walk
from ._util import choose, pick, read_or
from .decorators import decorator_target, decorators_of
from .diagnostics import diagnostic
from .nodes import _field, _text, called_name
from .crossing import _CALL_TYPES, _function_name, _top_level_function_defs, check_auth_from_sources


# ---- the whole-program auth core (§HC-A001, §HC-A002) -----------------------


def _has_provider(ctx):
    calls = filter(lambda n: n.type in _CALL_TYPES, ctx["nodes"])
    return any(called_name(ctx, c) == "register_auth_provider" for c in calls)


def _keyword_true(decorator, name):
    from .decorators import _keyword_value

    return _keyword_value(decorator, name) == "True"


def _is_authorizing_link(ctx, fdef):
    return any(
        decorator_target(d) == "link" and _keyword_true(d, "authorizes")
        for d in decorators_of(ctx, fdef)
    )


def _authorizing_links(ctx):
    links = filter(lambda f: _is_authorizing_link(ctx, f), _top_level_function_defs(ctx))
    return [{"name": _function_name(f), "fdef": f, "ctx": ctx} for f in links]


# inherits: hd=python/honest-check/honest-check.hd::_references_actor -> feature=specs/features/honest-check.feature::_references_actor requires an actor identifier reference in the body -> test=python/honest-check/conformance/probe__references_actor.py::probe__references_actor
# hd: _references_actor
def _references_actor(entry):
    body = _field(entry["fdef"], "body")
    return body is not None and any(
        node.type == "identifier" and node.text == b"actor" for node in walk(body)
    )


def _auth_diagnostic(rule_id, severity, entry, message):
    return diagnostic(entry["ctx"], rule_id, severity, message, entry["fdef"])


def _a001(links):
    return pick(
        len(links) > 0,
        lambda: [_auth_diagnostic("HC-A001", "warning", links[0], "no AuthProvider registered; actor-using operations are unverifiable")],
        lambda: [],
    )


def _a002(links):
    firing = filter(lambda e: not _references_actor(e), links)
    return [
        _auth_diagnostic("HC-A002", "error", e, "actor trusted from request input instead of the boundary")
        for e in firing
    ]


# inherits: hd=python/honest-check/honest-check.hd::check_auth -> feature=specs/features/honest-check.feature::check_auth -> test=python/honest-check/conformance/probe_check_auth.py::probe_check_auth
# hd: check_auth
def check_auth(sources):
    return check_auth_from_sources(sources)


# inherits: hd=python/honest-check/honest-check.hd::check_parsed_auth -> feature=specs/features/honest-check.feature::check_parsed_auth uses recovered provider and actor body evidence -> test=python/honest-check/conformance/probe_check_parsed_auth.py::probe_check_parsed_auth
# hd: check_parsed_auth
def check_parsed_auth(contexts):
    """Run the two identity rules over the project's code as one set: HC-A001 warns
    when no provider is registered yet an authorizing link exists; HC-A002 errors on
    an authorizing link that never names the boundary-resolved actor (§HC-A001,
    §HC-A002)."""
    links = []
    registered = False
    for ctx in contexts:
        registered = registered or _has_provider(ctx)
        links.extend(_authorizing_links(ctx))
    return pick(registered, lambda: _a002(links), lambda: _a001(links))
