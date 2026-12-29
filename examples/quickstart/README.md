# 5-Minute Honest Framework Quickstart

This folder holds the passing full-stack Honest-Code counterpart to the `DiscountCalculator` example in the root [README](../../README.md), using **exact scaled integers** (cents and basis points — zero IEEE-754 floats) connected to an **HTMX + `honest-format` HTML seam**.

## Files

- [`pricing.hd`](pricing.hd) — module contract declaring `Fault`, `_no_match_tier`, `discount_for`, and `route_table`.
- [`src/pricing/domain.py`](src/pricing/domain.py) — pure closed-table scaled-integer implementation (`MappingProxyType`, basis points `1500` / `3000`, half-up integer rounding, penny conservation `discount_cents + net_cents == amount_cents`, zero `float`, zero `if`, zero loops, zero silent fallbacks).
- [`src/pricing/routes.py`](src/pricing/routes.py) — declarative `route_table()` read by `honest-check` (`HC-REF001`) to verify HTMX actions without executing the app.
- [`templates/pricing.html`](templates/pricing.html) & [`templates/quote_fragment.html`](templates/quote_fragment.html) — zero-script HTMX form and fragment using `hx-post="/quote"`, `hx-target="#quote-result"`, and `hf-format="currency" hf-type="cents"` verified against `honest-format`'s closed vocabulary (`HC-REF004`).
- [`tests/test_pricing.py`](tests/test_pricing.py) — exhaustive closed-tier tests, exact half-up rounding (`1031` cents -> `155` + `876`), penny conservation, zero/negative boundaries, verbose `Fault` checks, and `route_table()` assertions.
- [`run_quickstart.sh`](run_quickstart.sh) — runs all five live gates end to end.

## Run it

From the repository root:

```sh
bash examples/quickstart/run_quickstart.sh
```

The script verifies `pricing.hd` with `honest-design`, enforces all 60 rules in `honest-check`, checks cross-file HTMX and `honest-format` template seams (`HC-REF001`, `HC-REF002`, `HC-REF004`), runs `pytest` at 100.00% line and branch coverage, and runs live source mutation testing with `honest_test.mutate_source`.
