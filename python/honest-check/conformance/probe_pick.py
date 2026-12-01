# scenario: pick calls only the selected thunk for either flag
# inherits: hd=python/honest-check/honest-check.hd::pick -> feature=specs/features/honest-check.feature::pick calls only the selected thunk for either flag
"""Require both nonempty results and exactly one selected call per flag.

P21 replay used the pinned HD and the 271-scenario normalized feature
(SHA-256 607fd6d1cc4e7b0aeb6f64feed29d40324744b41261d25c9a700ac7d8e58717d).
Checkout baseline (existing pick) and isolated conditional reference both
returned [] (exit 0). Each wrong variant ran in a fresh process and exited 1.

- Eager evaluation (true then false) and reversed selection both reported
  "pick(True) raised AssertionError: false thunk called" and
  "pick(False) raised AssertionError: true thunk called", in that order.
- Always true reported only the False failure above. Always false reported
  only the True failure above.
- Fabricated results returned ['data'] and ['worker'] with calls [] for both
  flags. Expected calls were ['true'] and ['false'], respectively.
- Duplicate selected calls returned the expected values with calls
  ['true', 'true'] and ['false', 'false'].
- Discarded returns gave [] for both flags with the expected call traces.
- Swallowing the unselected thunk's error returned the expected values with
  calls ['false', 'true'] and ['true', 'false'].
"""

from honest_check._util import pick


def probe_pick() -> list[str]:
    failures = []
    for flag, selected, unselected, value in (
        (True, "true", "false", "data"),
        (False, "false", "true", "worker"),
    ):
        calls = []

        def returning() -> list[str]:
            calls.append(selected)
            return [value]

        def forbidden() -> list[str]:
            calls.append(unselected)
            raise AssertionError(f"{unselected} thunk called")

        when_true, when_false = (returning, forbidden) if flag else (forbidden, returning)
        try:  # honest: ignore HC-P002: report wrong calls at the probe boundary
            result = pick(flag, when_true, when_false)
        except AssertionError as exc:
            failures.append(f"pick({flag}) raised AssertionError: {exc}")
            continue

        if result != [value] or calls != [selected]:
            failures.append(
                f"pick({flag}) returned {result!r} with calls {calls!r}, "
                f"expected {[value]!r} with calls {[selected]!r}"
            )
    return failures
