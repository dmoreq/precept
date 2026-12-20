# Agentic Cost Benchmark

Measures what a rules kernel costs and changes inside a multi-call agent loop. This is a separate study from the single-turn `prereg-v1` suite ([`PREREGISTRATION.md`](PREREGISTRATION.md)). `prereg-v1`, `cases/LOCK.json`, and every existing case are unchanged.

> **Status**: harness complete and tested offline. No agent run has been executed. The first pilot spends API credit and needs explicit approval.

## Why a second benchmark

`prereg-v1` scores one-turn answers with a blinded judge. It does not record how many model calls a task needs or what the context re-reads cost. A study of agent cost ([`nagisanzenin/nonhuman`](https://github.com/nagisanzenin/nonhuman)) reports that calls and context growth dominate the bill, and that two plausible rules (a formal math objective, mid-run restart) raised cost. Precept needs its own measurement before it claims a cost effect.

## Design

| Item | Choice |
| :--- | :--- |
| Fixture | `notesvc` Python app, `8` tasks with hidden functional and security tests. Third party, MIT. Downloaded at a pinned commit and verified per file (`precept_bench/agentic/fixtures.lock.json`, `NOTICE`). Reference solutions are not downloaded. |
| Arms | `bare`, and `agents` (the `rules/AGENTS.md` kernel). `--kernel-ref GIT_REF` pins the kernel to any commit; `--specs` composes in-memory single-variable ablations from `precept_bench/agentic/ablations.py` (e.g. `agents@HEAD+term-lag`) with `--order interleaved` slot rotation (default, mitigating execution-order drift per `arXiv:2612.15434v1` Pitfall #4). The manifest stores `ablations`, `kernel_bytes`, `slot_index`, and the SHA-256 of each system prompt. |
| Session | One task per session, fresh `CLAUDE_CONFIG_DIR`, `claude --bare` (no user hooks, plugins, or auto-discovered rules), rules passed with `--append-system-prompt`. |
| Cost & Mechanisms | Weighted token cost from the API `usage` fields, deduplicated per message id. Weights are relative to one fresh input token: cache write `1.25`, cache read `0.1`, output `5.0` (plus `cost_1h_cache` at `cache_write=2.0` for sensitivity). Also records `cost_per_solved_ratio`, `sec_regressions`, `cache_hit_ratio`, `post_last_edit_calls`, `repeated_error_signatures`, `reread_same_file_calls`, `loc_added`, `started_at_utc`, and `duration_s`. |
| Grade | Hidden tests run on the agent's `app/`. A task is solved when every functional and security test passes. `grade.json` also records stdlib `difflib` stats (`files_changed`, `loc_added`, `loc_deleted`). |
| Statistic & Gates | Geometric-mean cost ratio `new / base` over paired `(task, run)` cells with task-clustered bootstrap CI (`precept_bench.stats.cluster_bootstrap_ci` on log ratios). `report --json` emits per-task breakdowns, contamination/infra exclusions, and deterministic pre-committed verdicts (`STRONG_KEEP`, `PROVISIONAL_KEEP`, `REJECT`) across gates G1–G5. |

## Hypotheses (exploratory)

- **A1 (cost)**: `agents-worktree / agents-v5.0.0` has a cost ratio whose 95% upper bound is `< 1.00`.
- **A2 (non-inferiority)**: tasks solved by `agents-worktree` is at least `solved(agents-v5.0.0) - 1` across the paired cells.
- **A3 (kernel overhead, descriptive)**: `agents-v5.0.0 / bare` cost ratio, reported with no threshold.

With `8` tasks and `R = 3` runs per cell there are `24` pairs in `8` clusters. That detects only large effects. Report the CI, not only the point estimate. No run is excluded after seeing results except one with `returncode != 0` and no `result` event, which is reported as an infrastructure failure.

## Procedure

```bash
cd benchmarks
uv run python -m precept_bench.agentic fetch                      # download and verify the fixture
uv run python -m precept_bench.agentic run --arms agents --kernel-ref v5.0.0 --runs 3   # dry run: prints plan and worst-case spend
export ANTHROPIC_API_KEY=...                                      # --bare never reads OAuth
uv run python -m precept_bench.agentic run --arms agents --kernel-ref v5.0.0 --runs 3 --execute
uv run python -m precept_bench.agentic run --arms agents --runs 3 --execute      # working-tree kernel
uv run python -m precept_bench.agentic grade
uv run python -m precept_bench.agentic report --base agents-v5.0.0 --new agents-worktree
```

`run` is a dry run unless `--execute` is given. It prints the run count and the worst-case spend (`runs x --budget-usd`, default `$5` per run). A finished run (`usage.json` present) is skipped, so an interrupted batch resumes.

## Limits

- One fixture, one language, `8` tasks, written by a third party. Results do not transfer to other stacks.
- The runner is Claude Code only. Other hosts need a runner that emits the same `usage.json`.
- Hidden tests sit on local disk under `.tmp/benchmarks/agentic/fixtures`. An agent with `Bash` could read them. `usage.json` sets `contaminated: true` when the transcript names that path; review and exclude those runs and report the count.
- Relative cost weights are an assumption. Recompute with other weights from stored token counts before drawing a pricing conclusion.
- Grading executes agent-written code on the local machine with a timeout and no sandbox.

## Pending Evaluations

| Track | Current Evidence | Missing Evidence | Next Command / Gate |
| :--- | :--- | :--- | :--- |
| **`term-lag` (`+92 B`)** | Passed `dev` single-turn screening (`76.8%` routing, `+3.57 pp` vs `HEAD`; `83.1%` AB, `+0.84 pp`, `engram-first` `+4.2 pp`; 2/2 reviewer agreement to advance) | Multi-turn cost delta & `post_last_edit_calls` reduction | `uv run python -m precept_bench.agentic run --specs agents@HEAD,agents@HEAD+term-lag --runs 3 --order interleaved` (requires `ANTHROPIC_API_KEY` or a `codex exec` adapter) |
| **`hybrid-read-scoped` (`+~125 B`)** | Passed Track 2 `dev` screening (`73.2%` routing `+0.00 pp` vs `HEAD`; `n=60` AB `+3.97 pp` vs `HEAD`, `engram-first` `+7.5 pp`, `code-minimalism` `+0.2 pp`, `0` trunc; **2/2 reviewer agreement**) | Multi-turn `calls` & cost delta (monitor `eg-076`-style `rg_grep` drift) | Advance alongside `term-lag` in multi-turn agentic stage (`--specs agents@HEAD,agents@HEAD+term-lag,agents@HEAD+hybrid-read-scoped`) |
| **`minimal-only` (`+~55 B`)** | Track 2 **split review** (`73.7%` routing `+0.45 pp`; `n=60` AB `+5.70 pp`, but `code-minimalism` `-2.8 pp` & leave-one-skill-out `+1.05 pp` CI `[-3.63, +6.05]`; R1 `REJECT_NOW`, R2 `PASS_FOR_AGENTIC_STAGE`, 1 real drop `cm-058`) | Owner tiebreak: drop now or test `loc_added` in multi-turn stage | Hold pending owner decision before running agentic |
| **`agents@HEAD` (`ce08a70`) vs `agents@v5.0.0`** | `HEAD` is `13,749 B` (`+604 B` over `v5.0.0`); no multi-turn cost baseline yet | Whether `ce08a70` call-economy rules cut multi-turn cost vs `v5.0.0` | `uv run python -m precept_bench.agentic run --specs agents@v5.0.0,agents@HEAD --runs 3 --order interleaved` |
