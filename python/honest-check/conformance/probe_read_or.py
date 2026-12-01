# scenario: read_or preserves a present empty value and returns the supplied fallback on a miss
# inherits: hd=python/honest-check/honest-check.hd::read_or -> feature=specs/features/honest-check.feature::read_or preserves a present empty value and returns the supplied fallback on a miss
"""Check both ordered results of the guarded open-key read.

P21 evidence from fresh Python processes running this probe:
- Checkout baseline (_util.read_or): [] (exit 0).
- Isolated reference (table[key] if key in table else fallback): [] (exit 0).
- Falsey hit (table.get(key) or fallback), exit 1:
  ["app: expected [], got ['door']"]
- Empty miss (table[key] if key in table else []), exit 1:
  ["missing: expected ['door'], got []"]
- Tuple hit (tuple(table[key]) if key in table else fallback), exit 1:
  ['app: expected [], got ()']
- Swapped arms (fallback if key in table else table["app"]), exit 1:
  ["app: expected [], got ['door']", "missing: expected ['door'], got []"]

Verified input SHA-256 digests:
Feature: acbbd1639b2cfab0acc6933489f34b0f2fd031e0be15dad664213f2409492018
HD: f8fb9f5023a237253b14dccec8086ab6ce01e6a587cd249fbff1aefb2a3378f5
Pinned HD binding: 29d87dbd3eb716387693cb7c2108f72512efb9f8c200d639b6443cb610d75486
"""

from itertools import compress

from honest_check._util import read_or


def probe_read_or() -> list[str]:
    """Require the empty list on the hit and the nonempty fallback on the miss."""
    table = {"app": [], "worker": ["data"]}
    fallback = ["door"]
    present = read_or(table, "app", fallback)
    missing = read_or(table, "missing", fallback)
    return list(compress(
        (
            f"app: expected [], got {present!r}",
            f"missing: expected ['door'], got {missing!r}",
        ),
        (present != [], missing != ["door"]),
    ))
