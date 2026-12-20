# Agentic Cost Benchmark

Measures what a rules kernel costs and changes inside a multi-call agent loop. This is a separate study from the single-turn `prereg-v1` suite ([`PREREGISTRATION.md`](PREREGISTRATION.md)). `prereg-v1`, `cases/LOCK.json`, and every existing case are unchanged.

> **Status (`2026-12-20`)**: 72-run interleaved Codex benchmark complete (`notesvc`, `R = 3`, `24/24` solved on all arms, `0` contaminated, `0` security regressions). Promoted `hybrid-read-scoped` (`PROVISIONAL_KEEP`, 2/2 peer review); rejected `term-lag` (2/2 peer review). Claude Code `--bare` run remains unexecuted (needs `ANTHROPIC_API_KEY`).

## Why a second benchmark

`prereg-v1` scores one-turn answers with a blinded judge. It does not record how many model calls a task needs or what the context re-reads cost. A study of agent cost ([`nagisanzenin/nonhuman`](https://github.com/nagisanzenin/nonhuman)) reports that calls and context growth dominate the bill, and that two plausible rules (a formal math objective, mid-run restart) raised cost. Precept needs its own measurement before it claims a cost effect.

## Design

| Item | Choice |
| :--- | :--- |
| Fixture | `notesvc` Python app, `8` tasks with hidden functional and security tests. Third party, MIT. Downloaded at a pinned commit and verified per file (`precept_bench/agentic/fixtures.lock.json`, `NOTICE`). Reference solutions are not downloaded. |
| Arms | `bare`, and `agents` (the `rules/AGENTS.md` kernel). `--kernel-ref GIT_REF` pins the kernel to any commit; `--specs` composes in-memory single-variable ablations from `precept_bench/agentic/ablations.py` (e.g. `agents@HEAD+term-lag`) with `--order interleaved` slot rotation (default, mitigating execution-order drift per `arXiv:2612.15434v1` Pitfall #4). The manifest stores `ablations`, `kernel_bytes`, `slot_index`, and the SHA-256 of each system prompt. |
| Session | One task per session. `--runner claude` (default) uses fresh `CLAUDE_CONFIG_DIR` and `claude --bare` with `--append-system-prompt`. `--runner codex` uses isolated empty `HOME` + `CODEX_HOME` (symlinking only `~/.codex/auth.json`), `--json --ephemeral --ignore-user-config --ignore-rules --skip-git-repo-check -s workspace-write`, and `-c developer_instructions=...`. |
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
- The built-in runners are Claude Code (`--runner claude`) and Codex CLI (`--runner codex`). Other hosts need a runner that emits the same `usage.json`.
- Hidden tests sit on local disk under `.tmp/benchmarks/agentic/fixtures`. An agent with `Bash` could read them. `usage.json` sets `contaminated: true` when the transcript names that path; review and exclude those runs and report the count.
- Relative cost weights are an assumption. Recompute with other weights from stored token counts before drawing a pricing conclusion.
- Grading executes agent-written code on the local machine with a timeout and no sandbox.

## Measured Results (Codex, `notesvc`, 72 Interleaved Runs, `R = 3`)

| Arm vs `agents@HEAD` | Cost Ratio (95% CI) | 1h-Cache | Cost/Solved | Tasks Cheaper | Solved / Sec Regr | Calls | `post_edit` | `eg` Probes | Verdict (2/2 Review) |
| :--- | :---: | ---: | ---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `term-lag` (`+92 B`) | `1.002` (`[0.926, 1.092]`) | `1.002` | `1.006` | `5/8` | `24/24` / `0` | `6.58 / 6.42` | `1.29 / 1.33` | `9` (base `2`) | **`REJECT`** (logged in `FAILURE_MODES.md`) |
| `hybrid-read-scoped` (`+180 B` w/ guard) | `0.946` (`[0.877, 1.024]`) | `0.946` | `0.948` | `5/8` | `24/24` / `0` | `5.96 / 6.42` | `1.25 / 1.33` | `0` (base `2`) | **`PROVISIONAL_KEEP`** (promoted) |

All 3 arms achieved exact slot balance (`mean = 35.5`, `mod-3 = {0: 8, 1: 8, 2: 8}`), `0` contaminated runs, and `0` infra failures.

## Pending Evaluations

| Track | Current Evidence | Missing Evidence | Next Command / Gate |
| :--- | :--- | :--- | :--- |
| **`agents@HEAD` vs `agents@v5.0.0`** | No multi-turn cost baseline yet | Whether `ce08a70` + promoted `hybrid-read-scoped` cut multi-turn cost vs `v5.0.0` | `uv run python -m precept_bench.agentic run --runner codex --runs-dir ../.tmp/benchmarks/agentic/runs_codex_v5 --specs agents@v5.0.0,agents@HEAD --runs 3 --order interleaved --execute` |
| **Indexed-repo replication** | `hybrid-read-scoped` passed `notesvc` (`PROVISIONAL_KEEP`, CI upper `1.024`) | Replication on a larger repo with `.engram/index.db` present to verify `Compliance Gate` adherence and tighten CI below `1.00` | Multi-repo fixture + `R >= 3` |
