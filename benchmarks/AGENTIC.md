# Agentic Cost Benchmark

Measures what a rules kernel costs and changes inside a multi-call agent loop. This is a separate study from the single-turn `prereg-v1` suite ([`PREREGISTRATION.md`](PREREGISTRATION.md)). `prereg-v1`, `cases/LOCK.json`, and every existing case are unchanged.

> **Status**: harness complete and tested offline. No agent run has been executed. The first pilot spends API credit and needs explicit approval.

## Why a second benchmark

`prereg-v1` scores one-turn answers with a blinded judge. It does not record how many model calls a task needs or what the context re-reads cost. A study of agent cost ([`nagisanzenin/nonhuman`](https://github.com/nagisanzenin/nonhuman)) reports that calls and context growth dominate the bill, and that two plausible rules (a formal math objective, mid-run restart) raised cost. Precept needs its own measurement before it claims a cost effect.

## Design

| Item | Choice |
| :--- | :--- |
| Fixture | `notesvc` Python app, `8` tasks with hidden functional and security tests. Third party, MIT. Downloaded at a pinned commit and verified per file (`precept_bench/agentic/fixtures.lock.json`, `NOTICE`). Reference solutions are not downloaded. |
| Arms | `bare`, and `agents` (the `rules/AGENTS.md` kernel). `--kernel-ref GIT_REF` pins the kernel to any commit, so old and new kernels run as two labels (`agents-v5.0.0`, `agents-worktree`). The manifest stores the SHA-256 of each system prompt. |
| Session | One task per session, fresh `CLAUDE_CONFIG_DIR`, `claude --bare` (no user hooks, plugins, or auto-discovered rules), rules passed with `--append-system-prompt`. |
| Cost | Weighted token cost from the API `usage` fields, deduplicated per message id. Weights are relative to one fresh input token: cache write `1.25`, cache read `0.1`, output `5.0`. The CLI-reported `total_cost_usd` is stored beside it. |
| Grade | Hidden tests run on the agent's `app/`. A task is solved when every functional and security test passes. |
| Statistic | Geometric-mean cost ratio `new / base` over paired `(task, run)` cells, with a task-clustered bootstrap CI (`precept_bench.stats.cluster_bootstrap_ci` on log ratios). |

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
