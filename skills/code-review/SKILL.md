---
name: code-review
description: >-
  Review code diffs, audit public APIs, or inspect unpacked repo snapshots for
  correctness, safety, performance, YAGNI, and test coverage. Not for writing
  new features (python-pro), minimal rewrites (code-minimalism), Fowler
  smell/excess-LOC refactor plans (codebase-minimalism), or directory
  README/spec contract drift (codebase-contracts).
risk: safe
source: local
date_added: "2026-09-11"
---

# Code Review Skill

Review concrete diffs or an explicitly scoped existing API surface. Review the code, not the author. Zero findings is valid when evidence supports it.

- Load `references/public-api-audits.md` for package export, contract, consumer, and legacy audits (symbol deadness, shipped-wheel inspection, decision verdicts).
- Load `references/repo-snapshot-review.md` when reviewing an unpacked code archive, fresh clone, or colleague handoff with no PR diff.
- Load `references/goldfish-code-review-lenses.md` for non-trivial diffs (>= 100 LOC, new helpers/rules, multi-module, concurrency/security/public-API) or parallel Goldfish dispatch.
- Load `references/repo-hygiene-audit.md` when auditing `.gitignore` index hygiene or `.pre-commit-config.yaml` setup.

## When to Use
- Pull requests or local git diffs
- Quality gate before merging behavior or public-API changes
- Looking for bugs, security issues, over-engineering, or missing tests
- Auditing public API exports, contracts, actual consumers, and algorithm suitability
- Reviewing a repo snapshot or declarative skill bundle against its own README claims
- Peer-review step for non-trivial subagent code deliverables (diff + contract only)

## When Not to Use
- No concrete code surface or change to inspect
- Pure design discussion without concrete code (`doubt-driven-development` / `python-pro`)
- Starting a feature from scratch (implement first via `python-pro` / `rust-pro`, then review)

Keep review-only requests read-only. Implement fixes through the language skill only when requested; an audit backlog is not implementation authorization.

## Verifying Claims and Scans
- Verify scan scopes before reporting "clean" (`git grep` cross-check); classify benign mentions from live references (`references/repo-snapshot-review.md` §6).
- Prove artifact reachability using the loader's true resolution paths rather than flat directory probes.

## Related Skills
- Use **engram-first** to map change blast radius, reverse call closures, and call route impact (`eg callers`, `eg callees`, `eg impact`).
- Use **python-pro** to apply the requested fix in the language idiomatic to the codebase.
- Use **code-minimalism** when the diff contains bloat, unrequested abstractions, or messy control flow that needs behavior-preserving simplification.
- Use **codebase-minimalism** when the user asks to slim, debloat, reduce LOC, or audit a codebase for Fowler smells or cross-module duplication.
- Use **deprecation-migration** when the diff or review surfaces a legacy API that should be sunset.
- Use **codebase-contracts** when a directory README or spec documents the changed behavior.
- Use **python-testing** or crate tests when behavior changed without tests.
- Use **precommit-initialization** to set up automated pre-commit and pre-push gates before review.
- Use **rust-pro** when reviewing async Rust task, channel, or cancellation code.
- Use **ui-accessibility** for UI and WCAG review.
- Use **technical-reporting** for a Markdown audit handoff, or **html-report** for a single-file HTML audit page.
- Use **flutter-pro** when reviewing a Dart or Flutter diff for idiom, exhaustiveness, or async-safety compliance.
## Review Workflow & Gates

Select the review mode first: diff review (below), package export audit (`references/public-api-audits.md`), repo snapshot review (`references/repo-snapshot-review.md`), or declarative skill-bundle review (`references/repo-snapshot-review.md` §5).

For all modes:
- Capture git revision and dirty-tree scope; recheck before finalizing if concurrent edits occur.
- Separate static observations, independently executed failures, and proposed fixes. Never present an untested correction as a validated patch.
- Reproduce important delegated findings through the actual consumer when possible.
- Resolve every method and class a README or spec advertises against the built artifact; a documented API absent from the code is a **Critical** finding.
- When reviewing a refactor or deletion plan, verify that old and new paths were executed on identical inputs with matching observable outputs.

For diff reviews, execute automated and structural gates before manual semantic review:
1. **Automated Quality Pre-Flight Gate (Targeted & Deduplicated)**:
   - **Skip Non-Executable Changes**: Skip pre-commit and tests for docs, markdown, or static non-code diffs.
   - **Reuse Verified Proof**: Do not re-run passing test/lint outputs already provided for this exact diff.
   - **Targeted Pre-commit Only**: Run `pre-commit run --files <changed_files>` or direct checks (`ruff check <files>`, `pyright <files>`); never `--all-files`.
   - **Targeted Tests**: Run only affected module tests (`pytest -n 4 path/to/changed_test.py` or `cargo test <module>`).
   - If pre-commit or tests fail: halt deep review immediately and report failures as a **Critical** blocker.
2. **Risk-Based Multi-Lens Goldfish Dispatch (3-Tier)**:
   - **Fast path** (< 100 effective LOC, one module, no new helper, no async/security/crypto/public-API change): run the checklist in-thread. Spawn no subagent.
   - **Specialist escalation** (< 100 LOC touching async, security, auth, crypto, or public-API): dispatch `cr-correctness-invariants` + matching specialist (`cr-security-trust-boundary` or `cr-concurrency-memory-perf`). Run concurrently and reconcile in-thread.
   - **Core 3-lens swarm** (>= 100 LOC, new helpers/rules, multi-module): `cr-correctness-invariants`, `cr-mechanism-generalization`, `cr-codebase-reuse-and-contracts`.
   - **Full 5-lens swarm** (also I/O, async/threads, large data, auth, SQL, or paths): add `cr-concurrency-memory-perf` and `cr-security-trust-boundary`.
   - Keep lens 2 inside the diff (ad-hoc hardcoding, symptom band-aids, YAGNI, complexity) and lens 3 outside it (`git grep` reuse, stdlib, callers, contract drift). Never merge them.
   - Tier 1 native parallel: Antigravity `invoke_subagent`, Codex `spawn_agent`, OpenCode `Task`. Tier 2 sequential cold read for Zed, Grok, ZCode, or a single-thread CLI.
   - Pass only the persona card, diff paths, contract path, and pre-flight confirmation. Never pass author reasoning.
3. **Reviewability & Blast Radius Gate**:
   - **Reviewability Budget**: Diff exceeds 400 effective LOC (excluding lockfiles/fixtures) → **Important** (request splitting into stacked PRs).
   - **Separation of Concerns**: Diff mixes mechanical refactoring with behavioral logic → **Important** (request isolating refactors).
   - **Public Surface**: Public signature changed without backward compatibility or version bump → **Critical**.
4. **Omission Checklist (Verify What Is Missing)**:
   - **Error Path Cleanup**: Are open resources (files, sockets, DB transactions) released in failure branches?
   - **Callers & Dangling References**: Confirm every code, script, config, and doc reference to deleted/renamed symbols was retargeted via `git grep -nw '<name>' <rev> -- .` (never hand-written globs). Unresolved references are **Critical**.
   - **Observability**: Are new error states logged with contextual parameters? A new metric names the user-visible symptom first.
   - **Negative & Edge Tests**: Are empty collections, `None` inputs, and timeouts tested?
   - **Documentation Sync**: Update `CHANGELOG.md`, `__all__`, and `README.md` for public changes; run **codebase-contracts** drift check when a README or spec documents the behavior.
   - **Commit-Message Claims vs Artifact**: Verify concrete commit-message claims (e.g., "no longer references X", "removes Y") against the tree; if the tree still violates them, report a finding.
   - **Stale Backups**: Flag expired untracked backups (`> 24h`; `rules/AGENTS.md` §4 Backup Expiry & Cleanup) as **Suggestion**, or reclaim if authorized.
   - **`.gitignore` & `pre-commit` Hygiene**: Audit `.gitignore` (`rules/AGENTS.md` §4 Strict .gitignore & Language-Server Index Hygiene) and `.pre-commit-config.yaml` (**precommit-initialization**) via `references/repo-hygiene-audit.md`.

For amended commits, verify `git diff <old> <new> --name-only` contains ONLY requested changes and re-run the original check.
5. **Semantic & Architectural Review**:
   - **Correctness**: Does what it claims; edge and error paths; no obvious race conditions.
   - **Safety & Security**: Inputs validated; parameterized queries; no hardcoded or leaked secrets. Classify each control as Always, Ask first, or Never. Treat model output as untrusted input.
   - **Observability**: Name the user-visible symptom before adding a metric. Alert on that symptom, not on the suspected cause.
   - **Performance & Concurrency**: No extra work on hot paths; no shared mutable state across async tasks/threads without locks.
   - **Maintainability**: Hand structural smell inventories and cross-module duplication plans to **codebase-minimalism**, and local behavior-preserving simplification to **code-minimalism**. Do not open a second finding for the same row.
   - When a **codebase-minimalism** plan marks a hard-threshold breach from `rules/AGENTS.md` §3, record **Important**. Record **Critical** only when that plan marks it extreme: more than double the hard cap, with no written justification.
   - **Over-Engineering & YAGNI**: No single-implementation interfaces, unrequested dependencies, or speculative abstractions. Shortcuts use `# ponytail: <limit>`.

## Severity Levels (Text Only — No Emoji)
- **Critical** — must fix before merge (bugs, security flaws, data loss, test/lint failures, breaking API shifts)
- **Important** — should fix (complexity violations, missing error handling/tests, diff > 400 LOC)
- **Suggestion** — cleaner alternative with clear technical trade-off
- **Nit** — non-blocking style preference (<= 2 per review; never block merge)

Calibrate severity by reachability: unreachable latent defects are **Suggestion** (state rationale); reachable flaws escalate. Report contract clauses lacking automated hooks as unverified limitations, not guarantees.

## Output Format (Adaptive Depth)
Match response length to the artifact under review (`rules/AGENTS.md` §1 Adaptive Brevity):
- **Small snippets (< 30 LOC or single-function review questions)**: Give a direct 1–5 bullet verdict naming concrete defects (or confirming soundness if clean) and the minimal fix. Skip empty `Positive Notes`, `Questions`, or spec-request boilerplate.
- **Full PR diffs, multi-module reviews, or repo snapshots**:
  1. **Summary** — 1–3 sentences stating diff scope, pre-flight gate status, and overall verdict.
  2. **Findings** — Ordered by severity (`Critical` → `Nit`). Every `Critical` and `Important` finding MUST include:
     - **Location**: `path/to/file.py#L42-L46`
     - **Failure Scenario**: Concrete input or race condition that triggers the defect.
     - **Correction & Acceptance**: Smallest fix direction, drop-in replacement diff when helpful, and regression test criteria.
     - **Rationale**: Operational, security, or data integrity impact.
  3. **Positive Notes** — Highlight clean patterns or effective tests (omit if none).
  4. **Questions** — Clarify ambiguous architectural assumptions (omit if none).
  5. **Reconciliation Verdict** (multi-agent review only) — Record `PROPOSE FIX`, `CONTEST`, `ESCALATE`, or `DECLINE` per finding. `CONTEST` requires a file and symbol, spec clause, or command output. Never change severity while contesting. `ESCALATE` when the proof is outside every readable artifact.
