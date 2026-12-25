# The Honest Framework Integration-Test Challenge

> **Status:** This specification is open for public review. We will launch the live Challenge when `honest-test`, `honest-check`, the todo app built as a reference, and the CI image ship (M2 milestone). Cash bounties activate alongside infrastructure launch once grant funding lands. Until both gates land, you can review this spec and design pre-launch attacks for public credit.

We are putting one concrete, falsifiable claim on the line: when you build an app under Honest Framework rules, the tooling generates and runs a complete test suite directly from your declarations, so you do not need hand-written integration tests.

---

## The claim under test

The Honest Framework runs a two-stage pre-commit pipeline (`honest-check` followed by `honest-test`), combining structural contract checks with live execution:

- **`honest-check`** checks whether your code satisfies Honest Code structural rules and declares everything needed to generate the full test suite. If anything is missing or violates a rule, `honest-check` rejects the commit.
- **`honest-test`** generates the suite from those declarations and executes it live against your code. If any generated test fails, `honest-test` rejects the commit.

You write no tests by hand. Instead, you declare your vocabularies, `@link` pipelines, boundary recognizers, state machines, and BDD `.feature` files, and the runner turns them into your test suite. Because the generator covers every function with a declared role and every helper reachable from one, the pipeline enforces coverage structurally instead of relying on manual audits.

We are testing a direct claim: if an Honest Framework codebase generates and executes a complete suite from its declarations, you do not need integration tests. We built this challenge so the public can try to falsify it.

## How the challenge works

We host a public repository with a multi-user todo app built entirely on the Honest Framework. The app includes user registration and sessions, task CRUD, sharing with three permission levels (read-only, read-write, owner), ownership transfer, and task search.

In CI, the repo passes `honest-check` and the live `honest-test` suite in under 60 seconds with zero hand-written tests, and publishes the generated test report on every commit.

Anyone can open a pull request meeting **all four** criteria:

1. You modify only implementation code within the scope rules below.
2. You keep `honest-check` green, so your code still satisfies every structural contract and the generator builds the full suite.
3. You keep both `honest-test` and the BDD suite green.
4. You introduce a runtime bug an integration test would catch, meaning a realistic end-to-end test running against the real HTTP server and database would catch it with high probability.

Any challenger whose pull request meets all four criteria wins.

## Scope rules

### Files you may modify

You may edit implementation code inside `@link`-annotated functions, template files, and internal helpers.

### Files you may not modify

You may not edit vocabulary declarations, binding tables, `@link` declarations (signature, role, boundary flag, and auth metadata), state machines, invariant declarations, BDD `.feature` files, or config files.

If you think the spec itself is incomplete—meaning we underspecified a vocabulary or invariant so the generated suite could not catch a real bug—submit that as a separate, higher-tier finding. Such a finding exposes a gap in the framework's specification model rather than in the test generator.

### In-scope bug categories

Your bug must fall into one of the areas matching our public claims below:

- You introduce a logic bug inside a pipeline link producing wrong output.
- You introduce a serialization or rendering bug.
- You drop error handling at a boundary.
- You write a state transition violating a declared invariant.
- You weaken a guard so it allows a previously forbidden mutation.
- You introduce a composition bug corrupting values between links.
- You break routing or fault mapping.
- You introduce a multi-step aggregate bug violating an invariant.

### Out of scope

We exclude five classes of bugs from this challenge:

- We exclude security exploits against the running server, because we are testing functional completeness rather than penetration resistance.
- We exclude performance regressions, because slow code returning the right output does not count.
- We exclude bugs triggered only when external systems fail (network outages, full disks, or clock skew).
- We exclude resource lifecycle bugs surfacing only under sustained load.
- We exclude concurrency bugs inside code paths guarded by `example-auth-pro` (a black-box installed layer), while keeping concurrency bugs in FOSS-only code paths in scope.

## What "integration-test catchable" means

We count a bug as integration-test catchable if a reasonable end-to-end test—one starting the server, sending real HTTP requests, inspecting the HTTP responses, and checking the database—would catch it with high probability.

We apply no other bar for criterion 4. You do not need to prove user severity or exploitability; we only ask whether standard integration testing would have caught the bug. If an integration test would have caught your bug and our auto-generated suite missed it, you have falsified the claim for that category.

## What the framework publicly claims to catch

`honest-test` and `honest-check` claim to catch failures across nine areas:

- For **vocabulary coverage**, the runner feeds every member of every bounded vocabulary through every consuming pipeline.
- For **chain contracts**, the runner passes every valid output from link *N* into link *N+1*, and flags any downstream fault as a contract break.
- For **purity**, the runner verifies each pure link is deterministic, mutation-free, and free of I/O.
- For **idempotency**, the runner calls each pure pipeline twice with identical input and confirms identical output.
- For **state machines**, the runner exercises every `(state, event)` pair, checks that undefined transitions return explicit faults, and confirms the app rejects adversarial state or event tokens.
- For **state invariants**, the runner verifies every reachable post-state of every valid transition (including *K*-step sequences) satisfies all declared invariants.
- For **TOCTOU prevention**, whenever a persistence write checks authorization based on a prior read, you must fuse it into a single guarded mutation to prevent time-of-check to time-of-use bugs; `honest-check` rejects unfused patterns before commit.
- For **recognizer boundaries**, the runner generates adversarial neighbors of every valid token (edit-distance-1 strings, Unicode confusables, control characters, and length extensions) and confirms the recognizer rejects them.
- For **boundary isolation**, `honest-check` and `honest-test` verify non-boundary code performs no I/O and reads no non-deterministic sources.

`honest-check` also enforces three structural properties:

- Every function declares a role (`@link`, `@recognizer`, `@boundary`, `@helper`) or is reachable from one; `honest-check` rejects orphan code.
- Every pipeline carries BDD feature coverage at the requirement level.
- The runner exercises every entry in a dispatch table via its bounded vocabulary, and any unmatched value must hit the table's explicit `no_match` clause and return a verbose `Fault`.

If you introduce a runtime bug surviving all of these checks and an end-to-end integration test would catch it, you falsify our claim for that category.

## Bounty and attribution

We award tiered bounties to the first finder in each category, and we re-open each category once we patch the underlying spec gap. Cash payouts depend on grant funding; until funding lands, public attribution is the active credit, and we queue accepted findings for retroactive payout once funded.

- **Tier 1 ($50 first-finder, once funded)** covers a bug whose category matches a known framework claim.
- **Tier 2 ($100 first-finder, once funded)** covers a bug requiring a new claim or a meaningful spec extension.

When a challenger breaks a category, we follow a three-step loop:

1. We patch the spec to close the gap.
2. We re-run the patched pipeline against the winning mutation to confirm `honest-check` or `honest-test` now catches it before commit.
3. We re-open the category against the patched spec with a fresh $50 first-finder bounty (once funded).

Once funded, we cap exposure per round at roughly $450, and we expect ongoing payouts to settle around $50–$150 per year as categories harden.

**Attribution is permanent, both before and after funding.** We credit every winning challenger by name on the wall of Methodology Falsifiers, in the spec changelog for the fix, and in the next release announcement. We also list everyone who submits an attempt—including PRs caught by CI—with a "Tried" badge.

## Review process

When you open a pull request, CI runs inside an isolated container, executing `honest-check`, the auto-generated `honest-test` suite, the BDD features, and a smoke run against a deployed instance. If any check fails, the CI bot closes the PR and posts the exact failure reason as a comment.

When a PR passes every automated check, the bot applies the `pending-review` label and routes it to the review panel with an auto-generated screen recording of the mutated app running live. The panel judges only criterion 4: whether a realistic integration test would have caught the bug.

We publish a public post-mortem for every winning PR covering what broke, why the spec missed it, how the fix closes the gap, and what related mutations we checked. We also maintain a public leaderboard tracking total submissions, surviving categories, days since the last break, and named finders.

## Why the challenge is scoped this way

Open-ended contests like "break our security" or "find any bug anywhere" would not test our specific claim. We are testing whether Honest Framework's structural checks and auto-generated live suite can replace hand-written integration tests.

Because challengers may only modify implementation code covered by the auto-generated suite—while `honest-check` rejects unannotated or unreachable code—every submission tests the exact bug population the methodology claims to eliminate. A winning PR shows us a real gap we must close in the spec, while a challenge surviving sustained public scrutiny builds empirical evidence for the methodology.
