# Root-Cause Analysis: Attesting the Negative

Use Honest Framework's apophatic method (*via negativa*) when you debug a failure: instead of claiming you found the single ultimate cause, record the evidence you searched, state your causal method, and show where the chain stops. See the framework spec, "Apophasis: correctness attested by refusal," to see how the verification gate uses the same method.

## Why This Exists

Programmers doing shallow RCA stop at the **proximate** cause and declare victory: "it failed because `X` was `None`." You cannot falsify a positive claim like "X is the root cause" because you can never prove nothing upstream caused `X` to become `None`. Language models and hurried programmers often stop there because a confident summary sounds finished. When you stop at the proximate cause, you leave the underlying bug class open, and the same bug comes back under a different symptom.

Apophatic RCA gives you a falsifiable, reproducible claim instead. Rather than claiming you found *the* root cause, you attest a bounded **negative**: given a specific evidence set `E` and causal method `M`, the chain ends at `X` and you could identify no upstream factor. Other programmers can falsify your finding by expanding `E` or sharpening `M`, and they can reproduce it by re-running `M` over the same snapshot `E`. Like the verification gate, you prove what you could not find within a clear boundary and state that boundary up front.

## The Solver

Follow five steps to run an apophatic RCA:

1. **State the observed failure precisely** by writing down the symptom on its own, separate from any guess about its cause.
2. **Assemble the evidence set `E`** by collecting the bounded artifacts you will search—source code, git history (`blame`), traces and logs, config files, and the deploy timeline. Hash the snapshot `E` so another programmer can reconstruct the exact same input.
3. **Fix the method `M`** by defining and versioning your causal-link rule ("A caused B") and your traversal rule. Ground every causal edge in a **deterministic** signal wherever you have one—such as data flow, control flow, a correlated change, or strict temporal order. Use human or model judgment only when you have no deterministic signal, and **mark every judgment edge** clearly. Marked edges reproduce only up to the judge's version (the "pseudo" in a pseudo-proof), so grounding more of `M` in deterministic signals makes your result stronger.
4. **Trace to a fixpoint** by following `M` upstream through `E` until no earlier node satisfies `M`. The chain stops at `X`, which is the earliest cause your bounded search can reach rather than an unproven claim of ultimate causation.
5. **Attest the negative** by recording your bounded result: *under `E` (hash) and `M` (version), the causal chain terminates at `X`; no upstream factor was identified.* Anyone can verify your report by re-running `M` over `E`.

## Why Stating the Bound Matters

The originating cause may sit **outside `E`**—such as a vendor outage, a manual operational step, or a hardware fault—or remain **invisible to `M`** because no available signal grounds the link. When you state that bound openly, you make your report checkable rather than weaker. When you declare "X is the root cause" without a bound, you hide what you never inspected; when you state `E` and `M`, you tell the next programmer exactly where to widen the search if the bug returns.

## The Terminus and the Fix

When `X` points to a design choice—such as a missing invariant, an unowned mutation, or an unbounded input—you have found a bug **category**. Fix the design with a structural guardrail eliminating the whole category (see [principles/poka-yoke.md](../principles/poka-yoke.md): *which category of bug does this make structurally impossible?*) instead of patching only the failing call site. If you cannot **name the bug category your fix eliminates**, you have probably patched a proximate symptom and should keep tracing upstream.

In Honest Framework, `honest-observe` builds most of `E` for you: its unified event log and per-request records store control flow, queries, faults, and timing together so you read the causal graph from recorded facts instead of guessing.

## The Anti-Pattern: Fake RCA

In fake RCA, someone pairs an unbounded claim with a local patch—concluding "it failed because `X` was `None`" and adding a single `if X is None` check. They name no evidence set `E`, no method `M`, and no stopping rule, and their patch leaves every other path producing `None` untouched. If you do not state what evidence you searched and what method you used, you have guessed rather than run root-cause analysis.

## Checklist

Verify all seven items before you call a cause a root cause:

- [ ] You stated the symptom precisely, separate from any suspected cause.
- [ ] You recorded a hashable `E` (code, history, traces, config, deploy timeline).
- [ ] You recorded a versioned `M`, grounded deterministic edges, and marked judgment edges.
- [ ] You traced the chain to a fixpoint where no earlier node satisfies `M`.
- [ ] You stated the bounded **negative** ("under `E`, `M`, terminates at `X`; no upstream factor identified") instead of an unqualified "X is the root."
- [ ] You stated the bound clearly, noting what may lie outside `E` or remain invisible to `M`.
- [ ] At a design root, you added a structural guardrail eliminating the bug category and named that category explicitly.
