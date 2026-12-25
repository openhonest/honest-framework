# Research Protocol: Honest Framework Development Study

**Version:** 0.1 (Draft) **Date:** March 22, 2026 **Principal Investigator:** Adam Zachary Wasserman

---

## 1. Research Question

When teams hold process discipline constant during AI-assisted enterprise framework development, does an Honest Code architecture (pure functions, dispatch tables, flat composition, and DOM-as-state) yield measurably different outcomes than conventional architectures?

Secondary questions:
- What activity ratios (specification, coding, and refactoring) emerge in AI-assisted framework development from ideation through delivery?
- Do those ratios differ across language ports of the same spec?
- Does the conformance suite model (spec-as-FP-count) eliminate the need for function-point backfiring?
- How much refactoring do teams spend counteracting gradient descent across languages and teams?

---

## 2. Study Design

### 2.1 The Constant: Framework Specification

The Honest Framework spec defines 12 modules and 50 conformance laws across 3 levels (Core: 20 laws, Full: 42, Complete: 50). The spec stays language-agnostic, and each conformance law maps to one or more IFPUG elementary processes (see Appendix A). The spec serves as the control variable so every team builds identical functional scope.

### 2.2 The Variables

| Variable | Type | Values |
|----------|------|--------|
| Architecture | Independent | Honest Code (prescribed) vs. implementor's choice |
| Language | Independent | Python, JavaScript, Ruby, Go, PHP, Elixir |
| Team | Independent | PI (Python), arm's-length teams (other languages) |
| Process discipline | Controlled | Structured AI-SDLC required for all participants |
| AI tools | Controlled | AI coding assistants permitted under SDLC constraints |
| Specification | Controlled | Same conformance suite for all implementations |

### 2.3 Measurement Points

**Primary outcome:** Conformance laws satisfied per FTE-month, by module and by language.

**Secondary outcomes:**
- Activity ratios: specification, coding, and refactoring (from commit prefixes)
- Lines of code per conformant law (measuring architectural verbosity)
- Time-to-conformance per module (from time logs)
- Defect rate per conformant law (from `fix:` commits)
- Code delete/add ratio (measuring refactoring intensity)
- Automated test coverage at conformance

### 2.4 Phases

During **Phase 0 (specification completion)**, the PI finishes the remaining ~1–5% of the spec and maps each conformance law to IFPUG elementary processes. We instrument Phase 0 as well to capture AI-assisted ideation and design.

During **Phase 1 (Python reference build)**, the PI builds `honest-py` across all 12 modules until the full conformance suite passes, establishing baseline activity ratios under Honest Code, time-to-conformance benchmarks per module, and a reference repo for other teams to inspect.

During **Phase 2 (multi-language ports)**, independent teams build the other language ports. Each team receives the complete spec, a conformance suite adapted to its language's property-based testing framework, the structured SDLC guidelines, the commit convention, and optional access to the Python reference repo.

Each team chooses its own architecture within its language's idioms. Some teams may adopt Honest Code while others use conventional patterns (classes, inheritance, ORMs); we vary architecture as the independent variable.

---

## 3. Instrumentation

### 3.1 Commit Convention (All Participants)

Every commit message must begin with one of these prefixes:

| Prefix | Category | Description |
|--------|----------|-------------|
| `spec:` | Specification | Changes to .md, .feature, specification documents |
| `design:` | Design | Architecture decisions, diagrams, API design |
| `impl:` | Implementation | New code implementing spec requirements |
| `refactor:` | Refactoring | Restructuring existing code without changing behavior |
| `test:` | Testing | Test code, test infrastructure, coverage improvements |
| `fix:` | Bug fix | Correcting defective code |
| `chore:` | Maintenance | Dependencies, CI/CD, tooling, config |
| `docs:` | Documentation | README, comments, usage examples (not spec) |

**Enforcement:** A pre-commit hook validates each prefix and rejects commits lacking a valid prefix.

### 3.2 Time Tracking

Participants record session-level time via a shell hook:

```bash
# In .zshrc or project hook:
# Logs session start/stop with project and phase context
honest_time_start() {
    echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) START $1 $(pwd)" >> ~/.honest-research/time.log
}
honest_time_stop() {
    echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) STOP $1 $(pwd)" >> ~/.honest-research/time.log
}
```

Participants log start and stop timestamps per work session rather than per commit.

### 3.3 Conformance Tracking

Each module maintains a conformance status file:

```yaml
# conformance-status.yaml (in each implementation root)
module: honest-type
language: python
laws:
  HT-1: { status: pass, date: 2026-04-01, commit: abc1234 }
  HT-2: { status: pass, date: 2026-04-01, commit: abc1234 }
  HT-3: { status: fail, date: null, commit: null }
  # ...
level: core  # current conformance level achieved
```

Teams update this file manually whenever a law moves from fail to pass, recording the commit hash for traceability.

### 3.4 Function Point Mapping and Triangulation

We map each conformance law to IFPUG elementary processes before teams start coding (see Appendix A). Whenever a law passes, we count its function points directly as delivered without backfiring or estimation.

We count infrastructure function points (CI/CD, containerization, documentation systems) separately using the feature/screen method from Paper 1.

#### 3.4.1 Three measures, triangulated

Just as the framework verifies correctness across three complementary lenses (structural contract checks, exhaustive test generation, and behavioral Gherkin scenarios), we triangulate delivered function points across three independent measures:

- **M1 (Function count)** tracks every roled function, which carries at least one Gherkin scenario (and extra scenarios where it branches; see `honest-gherkin-architecture.md` §9) enforced by `feature-gate.sh`. When we count those specified, test-verified functions, we obtain a direct function-point count at the finest granularity without backfiring or estimation.
- **M2 (Conformance-law / IFPUG count)** adds the function points of the IFPUG elementary processes mapped to each passing conformance law (Appendix A), measuring delivery at framework-conformance granularity.
- **M3 (Feature/screen count)** counts application-surface features and screens using the method from Paper 1.

Because M1, M2, and M3 cover overlapping but non-identical scopes, they never match numerically. We track velocity for each measure and inspect both their agreement and the shape of their disagreement.

#### 3.4.2 Divergence: mild is acceptable, wild is a defect signal

We denote by `d` the pairwise relative divergence between any two measures, computed over both their common scope and their velocity (rate of change, rather than raw totals alone).

- **Mild divergence (`d` within tolerance `T`)** is logged without halting, because it reflects routine granularity noise: one chain spans several functions and Gherkin scenarios, maps to fewer IFPUG elementary processes, and aggregates differently under feature/screen counting.
- **Wild divergence (`d` exceeding `T`)** halts the function-point claim for that increment and triggers investigation, where the sign of `d` pinpoints the defect:
  - When **M1 ≫ M2/M3** (more Gherkin scenarios than laws or features account for), the team either over-decomposed, padded trivial functions, or built real behavior not yet captured as a law or feature (a spec gap to close upward).
  - When **M1 ≪ M2/M3** (fewer Gherkin scenarios than laws or features claim), a law or feature claims scope that no function specifies, exposing a coverage gap.
  - When **levels agree while velocities diverge**, the team is claiming function points faster than it authors Gherkin scenarios (spec-after-the-fact).

We record the root cause of every wild divergence in the decision log (§3.5). We calibrate `T` and any direction-specific sub-thresholds in Phase 0 from observed inter-measure variance and report them as fixed study parameters rather than tuning them afterward.

### 3.5 AI Involvement Log

During the Python reference build, the PI maintains a lightweight CSV capturing AI involvement per activity:

```
# ~/.honest-research/ai-log.csv
date,phase,activity,ai_involvement,notes
2026-03-22,spec,conformance law HT-8 drafting,ai-assisted,Claude helped formalize the property
2026-03-23,design,persist API design,human-originated,sketched on paper first
2026-03-24,impl,classify() function,ai-generated-reviewed,Claude wrote first draft; refactored twice
```

Categories for `ai_involvement`:
- `human-only` — no AI tools used
- `human-originated` — human conceived; AI may have helped with syntax
- `ai-assisted` — collaborative; human directed, AI contributed substantially
- `ai-generated-reviewed` — AI produced first draft; human reviewed and modified
- `ai-generated-accepted` — AI produced; human accepted with minimal changes

This log captures AI involvement across the full lifecycle (ideation → specification → design → implementation → testing → refactoring).

---

## 4. Arm's-Length Team Requirements

### 4.1 License Condition

Teams implementing the Honest Framework spec under [TBD] license agree to four research participation rules:

1. Use the commit prefix convention (Section 3.1).
2. Maintain the `conformance-status.yaml` file (Section 3.3).
3. Export monthly git stats via `git log --all --numstat --format="COMMIT:%H %ad %s" --date=format:"%Y-%m-%d"`.
4. Complete a brief monthly survey (5 questions, under 5 minutes):
   - Team size (FTE)
   - AI tools used
   - Architectural approach (whether the team followed Honest Code principles, and which ones)
   - Biggest technical challenge this month
   - Hours worked (approximate)

### 4.2 What Teams Receive

Each participating team receives:
- The complete spec (all 12 module specs)
- The conformance suite adapted to its language's PBT framework
- Structured SDLC guidelines (from Paper 1)
- A pre-commit hook enforcing commit prefixes
- Optional access to the Python reference repo
- Optional architectural consultation with the PI

### 4.3 What Teams Choose

Each participating team freely chooses:
- Its own architecture within language idioms
- Its own internal practices beyond the SDLC minimum
- Its own AI tools
- Its own team structure

---

## 5. Relationship to Paper 1

Paper 1 (*"Process Discipline as the Key Variable"*) established process discipline as the key variable in AI-assisted enterprise development, supported by architectural expertise and a clean codebase.

We extend Paper 1 in four ways:

1. **Prospective design** replaces Paper 1's retrospective review by instrumenting work from day one.
2. **Architecture as a variable** varies architecture across teams building to the same spec, whereas Paper 1 held architecture constant.
3. **Real function points** count function points directly from the conformance suite, whereas Paper 1 estimated them via backfiring.
4. **Multi-team replication** repeats measurements across independent teams rather than observing one team.

---

## 6. Expected Outputs

### 6.1 Paper 2 (Target)

Working title: *"Architecture and AI: A Prospective Multi-Language Framework Development Study"*.

We aim to contribute:
- The first prospective study of AI-assisted framework development instrumented from ideation
- Direct function-point measurement without backfiring in AI-assisted work
- Activity ratio benchmarks (spec, code, and refactor) for structured AI-assisted work
- Empirical comparison of Honest Code versus conventional architecture under the same spec and process
- Cross-language productivity data on identical functional scope

### 6.2 Data Artifacts

We will release five artifact sets:
- Complete git histories with semantic commit prefixes
- Session-level time logs
- AI involvement logs (PI Python repo)
- Conformance tracking records
- Monthly survey responses (arm's-length teams)

---

## Appendix A: Conformance Law to Function Point Mapping

*We will complete this mapping before Phase 1 begins.*

We will map each conformance law to IFPUG elementary processes:
- **EI (External Input):** A function processing data arriving from outside the boundary.
- **EO (External Output):** A function presenting data with processing logic.
- **EQ (External Inquiry):** A function presenting data without processing logic.
- **ILF (Internal Logical File):** A user-maintainable data group.
- **EIF (External Interface File):** A referenced data group.

The 50 conformance laws span 12 modules, with a preliminary estimate of 150–250 FP at Full conformance that we will refine during Phase 0.

Wherever a law's elementary processes map to specific functions, we record the Gherkin scenarios those functions carry so M2 (law/IFPUG count) and M1 (Gherkin count) reconcile by construction where their scopes overlap; our triangulation rules (§3.4.1–3.4.2) govern everywhere else.

---

## Appendix B: Structured SDLC Requirements (from Paper 1)

Every participating team must follow six process rules held constant from Paper 1:
1. Author written specs before coding.
2. Define conformance laws (behavioral tests) before coding.
3. Implement test-first.
4. Review AI-generated code architecturally.
5. Run pre-commit hooks for formatting, linting, and commit-prefix validation.
6. Run automated quality pipelines.
