---
name: tech-research
description: >-
  Deep Tech, Academic, or Hybrid research evaluating >= 3 viable, structurally
  distinct options to select the best fit (papers, benchmarks, Context7 docs,
  and production trade-offs). Not for implementing (python-pro), plotting
  (data-visualization), or EDA (data-science).
risk: safe
source: local
date_added: "2026-08-23"
---

# Tech Research Skill

Run deep technical, academic, or hybrid research across `>= 3` viable options to pick the best fit for the current problem under real project constraints.

## When to Use
- `Tech & Approach Selection Gate` (`rules/AGENTS.md` §2): adding a new external dependency/technology, choosing an unestablished algorithm/model/approach, or replacing an existing stack component.
- Comparing classic vs modern methods, benchmarks, or SOTA literature for a specific task.
- Looking up version-sensitive library/framework API docs via Context7 MCP.
- Evaluating trade-offs to decide an implementation or architecture option.

## When Not to Use
- Existing codebase helpers or stdlib already solve the task (`Code Generation Ladder` in `rules/AGENTS.md` §2).
- Small mechanical choices or basic concept explanations requiring no external evidence.
- User explicitly pinned the technology/library and no critical risk or mismatch surfaces.
- EDA/modeling (`data-science`), Plotly (`data-visualization`), or pure coding/debugging with no option selection.
- Multi-criteria KPI tuning matrices on an already-chosen direction (`algorithm-optimization`).

## Research Process

### 1. Clarify Scope & Select Research Track
- Define the exact problem, output contract (avoid conflating adjacent tasks, e.g. query completion vs entity retrieval), and hard constraints (latency, memory, licence, runtime, data size, ops, backend request budget).
- Trace the real trigger path before claiming savings (e.g. if search runs only on submit, local suggestions cannot reduce per-keystroke calls that do not exist). Identify untouched components; compare in-process/client lookup before adding per-input backend calls.
- Select one research track from the context:

| Track | Typical Scope | Primary Protocol & Sources |
| :--- | :--- | :--- |
| **`Tech`** | Libraries, frameworks, databases, infra, protocols | Inspect repo manifest first; `references/context7-docs-lookup.md`, official docs, licence, maintenance, breaking changes, production postmortems, local probe |
| **`Academic`** | Algorithms, ML/NLP/IR, ranking, optimization, theory | `references/academic-literature-lookup.md`; seminal baseline + recent survey + top challengers, `peer-reviewed` vs `preprint` tags, reproducible open eval |
| **`Hybrid`** | Applied ML, search/IR, storage engines, distributed systems | Run both tracks together; separate `SOTA on paper` from `production-proven` columns explicitly |

### 2. Gather `>= 3` Structurally Distinct, Viable Candidates
- **`>= 3` Diversity & Anti-Strawman Floor**: Evaluate at least 3 viable, structurally distinct options—typically (1) Classic/Incumbent Baseline, (2) Battle-Tested Production Standard, and (3) Modern/SOTA Challenger.
- Do not pad with weak, deprecated, or strawman options to hit `>= 3`. If the ecosystem genuinely holds `< 3` viable options, document the exact search queries and elimination proof.
- For `Tech` tracks, inspect project manifests and installed packages first. Verify exact required operations in upstream docs and a minimal local probe (a prefix iterator is not a weighted top-k suggester; a substring automaton is not a prefix index). Check licence, supported runtimes, loading, refresh/update model, and maintenance.
- For `Academic` tracks, follow `references/academic-literature-lookup.md`: read model cards/raw repo READMEs (`/raw/main/README.md`) as data rather than rendered HTML summaries, and hunt for a public reproducible benchmark with documented licence and slice breakdown.
- Always include classic baselines and record **speed alongside accuracy**—a classic method 60x faster at equal accuracy is a first-class finding, not a footnote.

### 3. Hard-Constraint Gate & Comparative Analysis
Run a **Hard-Constraint Pass/Fail Gate** (licence, runtime/OS, latency/RAM budget, ops/integration boundary) to eliminate disqualified candidates *before* comparing soft trade-offs. Retain the `3–5` strongest passing options (`>= 3` floor unless `< 3` proof is documented).

| Criterion | Key Questions |
| :--- | :--- |
| **Effectiveness** | Accuracy/quality on comparable splits or real tasks |
| **Practicality** | Implementation, debugging, and maintenance effort |
| **Resource Cost** | Compute, memory, latency, data, and downstream calls per action/session |
| **Maturity** | Battle-tested production standard vs experimental/preprint |
| **Interpretability** | Can outputs and failures be explained? |
| **Ecosystem** | Tooling, community, active maintenance, integrations |
| **Migration / Integration** | Stack fit; new service or dependency required? |
| **Operations** | Native ranking vs separate scorer? Online refresh without stalling? |
| **Trade-offs** | Concrete strengths, failure modes, and risks |

### 4. Verify & Recommend the Best Option
Follow `rules/AGENTS.md` §2 (`Tech & Approach Selection Gate` and `Architecture Ownership`):
- **Probe close contenders**: When top 2 options are close and locally testable, run a cheap probe or micro-benchmark before picking a winner. Mark anything not actually run as `reported` or `est.` inline in the row.
- **Declare the winner**: State the best option tied directly to project constraints, **rejection rationale** for every other candidate, and **reversal triggers** (what metric, scale, or constraint change would flip the verdict to Option #2).
- **Decision authority (reversibility tiering)**:
  - *Hard-to-reverse or new external dependency/infra*: present the verdict, evidence, and reversal triggers; wait for owner approval before committing.
  - *Reversible internal approach/algorithm*: proceed autonomously and report the concise `>= 3`-option table.
  - *Open product/system-architecture trade-off with no objective winner*: defer unranked under `Architecture Ownership` (`rules/AGENTS.md` §2).
- **Measured reversals beat literature guesses**: If an arm costs ~hours to run, measure it. Report negative results (e.g. higher-order model slower and worse than incumbent) immediately.
- **Do not confuse sparsity with zero value**: Low hit-rate alone (e.g. 19%) does not justify removal; the miss path may carry discriminative signal. Do not recommend removal without running the removal arm.
- **Prefer representation fixes over architecture swaps**: When an incumbent loses on memory or load time, test a container/encoding swap first (e.g. 500 MB dict -> 19 MB trie) before switching model families.

## Output Guidance & Structure
Answer in chat unless the owner asks for a saved file (`technical-reporting`).
1. **Recommendation** — winning option, research track (`Tech`/`Academic`/`Hybrid`), and reversibility tier.
2. **Hard-Constraint Gate & Comparison Table** — `>= 3` viable options with pass/fail gates and measured/`reported`/`est.` cells.
3. **Candidate Breakdown & Rejection Rationale** — concise pros/cons, fit, and why each non-winner lost.
4. **Trade-offs, Risks & Reversal Triggers** — exact conditions under which Option #2 wins.
5. **Next Steps** — owner approval (if hard-to-reverse/new dep), POC/benchmark, or immediate execution.

For a locked durable choice, add an **ADR** block: Context, Decision, Alternatives Considered (with rejection reasons), Consequences.

## Principles
- Prefer recent evidence and production usage over pure theory; separate `SOTA on paper` from `widely used in practice`.
- **Slice variance can dominate model variance**: When published matrices span registers/domains/lengths, compare within-slice vs across-slice spread. If across-slice is larger, recommend covering the slices before picking a bigger model.
- **Autocomplete / log-replay rigor**: Inventory actual log schema, dates, support distribution, and catalog coverage via bounded read-only scans. Completed-query logs lack typing prefixes and acceptance: synthetic prefixes support offline recall only, not causal claims about fewer backend calls. Freeze chronological folds before building vocabulary; label catalog-enhanced replay without historical snapshots as temporally contaminated and keep a log-only out-of-time arm.
- **Decouple representation from ranking**: Hold candidate IDs/weights fixed across arrays, tries, and FSTs; test log/catalog/suffix sources as separate quality arms. Report candidate recall, ranked quality, and downstream success separately; isolate lookup time from p95/p99 end-to-end latency. Cross-domain paper metrics cannot predict local search accuracy.
- **Slower at equal accuracy loses**: Quote both axes in the same row; never swap a fast classic decoder for a neural model unless it wins on a slice the user cares about.
- **Lead with corrections**: If new evidence contradicts a prior number, re-measure, patch the saved plan, and mark the old figure superseded.

## Handoff to Spec and Report
- When the selection hardens into a design, hand constraints, rejected options, and evidence rows to **spec-driven-design** without restating the survey.
- When saving a durable file, hand evidence to **technical-reporting** at `docs/reports/YYYY-MM-DD_<topic>.md` following the artifact slug and containment rule in `rules/AGENTS.md` §4.
- Unresolved surveys stay in chat; do not create a spec or report by default.

## Related Skills & References
- `references/context7-docs-lookup.md` — Context7 MCP version-sensitive library doc lookup (`Tech`/`Hybrid`).
- `references/academic-literature-lookup.md` — primary paper search & evidence audit (`Academic`/`Hybrid`).
- **spec-driven-design** (design spec handoff), **doubt-driven-development** (lock-in review), **algorithm-optimization** (KPI validation), **technical-reporting** (saved report/ADR).

## Final Checklist
- [ ] Research track explicitly chosen (`Tech`, `Academic`, or `Hybrid`)
- [ ] `>= 3` structurally distinct, non-strawman options evaluated (or `< 3` search proof recorded)
- [ ] Hard-constraint pass/fail gate applied before soft trade-offs
- [ ] Unrun claims labeled `reported` or `est.` inline; close contenders probed locally when cheap
- [ ] Winning option, per-option rejection rationale, and reversal triggers stated
- [ ] Reversibility-tiered decision authority respected (approval vs autonomous vs `Architecture Ownership`)
- [ ] Output concise, grounded, and decision-focused
