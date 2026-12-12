# scenario: _hc_p004 uses the nearest owner and its own boundary evidence
# inherits: hd=python/honest-check/honest-check.hd::_hc_p004 -> feature=specs/features/honest-check.feature::_hc_p004 uses the nearest owner and its own boundary evidence
"""A boundary lookup must advance even when the enclosing block is not itself an owner."""

from honest_check import build_context
from honest_check.io_rules import _hc_p004


class _BoundedBlock:
    def __init__(self, node):
        self.node = node
        self.reads = 0

    @property
    def type(self):
        self.reads += 1
        if self.reads > 8:
            raise AssertionError("owner lookup revisited the same non-owner block")
        return self.node.type

    def __getattr__(self, name):
        return getattr(self.node, name)


class _CallWithBoundedParent:
    def __init__(self, node):
        self.node = node
        self.parent = _BoundedBlock(node.parent)

    def __getattr__(self, name):
        return getattr(self.node, name)


def probe_p004_owner_progress():
    source = b'function interior() { fetch("/path"); }'
    ctx = build_context(source, "owner.js", {})
    call = next(node for node in ctx["nodes"] if node.type == "call_expression")
    findings = _hc_p004({**ctx, "nodes": [_CallWithBoundedParent(call)]})
    actual = [(finding["rule_id"], finding["source_location"]) for finding in findings]
    expected = [("HC-P004", "owner.js:1:23")]
    return [] if actual == expected else [f"owner walk: {actual!r} != {expected!r}"]
