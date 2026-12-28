# 5-Minute Honest Framework Quickstart

This folder holds the passing Honest-Code counterpart to the `DiscountCalculator` example in the root [README](../../README.md).

## Files

- [`pricing.hd`](pricing.hd) — module contract declaring the `Fault` record, closed `_no_match_tier` fault builder, and `discount_for` entry function.
- [`src/pricing/domain.py`](src/pricing/domain.py) — pure closed-table implementation (`MappingProxyType`, zero `if`, zero loops, zero silent fallbacks).
- [`tests/test_pricing.py`](tests/test_pricing.py) — exhaustive closed-tier tests, boundary check (`0.0`), and verbose `Fault` assertions.
- [`run_quickstart.sh`](run_quickstart.sh) — runs all four gates end to end.

## Run it

From the repository root (after `cd python && uv sync --all-packages`):

```sh
bash examples/quickstart/run_quickstart.sh
```

The script verifies `pricing.hd` with `honest-design`, enforces all 60 rules in `honest-check`, runs `pytest` at 100.00% line and branch coverage, and runs live source mutation testing with `honest_test.mutate_source`.
