# scenario: _owned_bindings preserves explicit module import identities
# inherits: hd=python/honest-check/honest-check.hd::_owned_bindings -> feature=specs/features/honest-check.feature::_owned_bindings preserves explicit module import identities
"""Extract lexical import names from a recovered Python input."""

from honest_check.context import build_context
from honest_check.role_graph import _owned_bindings


def probe_owned_bindings():
    ctx = build_context(b"import peer.work\nimport a.b as c\nfrom .jobs import run as act\nfrom . import local\nfrom ...disconnected import wrong\nleft, right = (1, 2)\nbroken =\n",
                        "pkg/door.py", {})
    ctx["role_source"] = {"module": "pkg.door", "source": "/pkg/door.py"}
    expected = {"peer": "peer", "c": "a.b", "act": "pkg.jobs.run", "local": "pkg.local"}
    actual = _owned_bindings(ctx)
    failures = [] if actual == expected else [f"visible bindings: expected {expected!r}, got {actual!r}"]
    raw = (
        b"from ..bridge import target as resolved\n"
        b"from .shared import plain\n"
        b"import other as one, other as two, other as three\n"
        b"import other as four, other as five\n"
        b"def one(): pass\n"
        b"class two: pass\n"
        b"@marker\ndef three(): pass\n"
        b"four = 1\n"
        b"five += 1\n"
    )
    ctx = build_context(raw, "pkg/sub/door.py", {})
    ctx["role_source"] = {"module": "pkg.sub.door", "source": "/pkg/sub/door.py"}
    expected = {"resolved": "pkg.bridge.target", "plain": "pkg.sub.shared.plain",
                "one": None, "two": None, "three": None, "four": None, "five": None}
    actual = _owned_bindings(ctx)
    if actual != expected:
        failures.append(f"ordered lexical rebindings: expected {expected!r}, got {actual!r}")
    return failures
