# Adding a rule

When you add a rule, you must update four cross-checked locations. The repository gates verify all four and fail the build if you miss one:

1. **Check function and registry:** Write `check_hc_pNNN(root, source, path)` in the appropriate rule-family module (such as `honest_code_rules.py` for structural rules), then import and register it in `_ALL_CHECKS` in `rules.py`. Your check function reads only the parse tree and returns diagnostics.
2. **Rule catalogue:** Add the rule to `specs/rules.json` with `emitted_by_honest_check` set to `true`. Otherwise, `rules-check.py` flags it as undeclared and fails the build.
3. **Adoption level:** Assign the rule to a level in `adoption.py`. Otherwise, `honest-check` emits it only at `info` severity without blocking builds, and `rules-check.py` flags the omission.
4. **Level counts:** Update the hand-pinned totals in `conformance/laws_hc.py`: bump the `"N of N rules enforced"` header counts, increment the JSON `enforced_rules` count, and add the rule ID to `expected_membership` for its assigned level.

You must also add a Gherkin scenario named after your check function in `specs/features/honest-check.feature`. The feature gate enforces a one-to-one mapping between check functions and scenarios.

## Build order

Follow this sequence: update the specification first, add the feature scenario, write the test cases, implement the check function, and finally update the three registry files above. In `specs/02-code-quality/honest-check-architecture.md`, add a row to the rule table, a row to the rationale table, and a detail section. For tests, add a conformance entry in `conformance/suite.json` and generative cases in `conformance/laws_hc_rules.py` with both firing and non-firing inputs.

## Coverage

`honest-check` requires 100% line and branch coverage across its own source, so your new check function must contain no unreachable branches. Omit redundant defensive guards (such as testing whether a required grammar argument node exists), because the coverage gate catches dead branches and Honest Code forbids defensive interior checks.
