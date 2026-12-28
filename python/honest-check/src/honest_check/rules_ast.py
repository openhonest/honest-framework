"""Shared pure selection helpers used by both the construction and per-file rule groups."""

from honest_parse import language_of
from .nodes import canonical_name


def _calls_named(ctx, name):
    calls = filter(lambda n: n.type == "call", ctx["nodes"])
    return filter(lambda c: canonical_name(ctx, c) == name, calls)


def _language(ctx):
    return language_of(ctx["path"])["ok"]


def _top_level_functions(ctx):
    top = list(filter(lambda node: not node.has_error, ctx["root"].named_children))
    direct = list(filter(lambda n: n.type == "function_definition", top))
    decorated = filter(lambda n: n.type == "decorated_definition", top)
    inner = map(
        lambda d: next(filter(lambda c: c.type == "function_definition", d.named_children), None),
        decorated,
    )
    return direct + list(filter(lambda f: f is not None, inner))
