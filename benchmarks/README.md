# Precept Skill Benchmarks

Local-first 4-arm benchmark harness for `precept` using the `kaggle-benchmarks` SDK and Kaggle Model Proxy. Hypotheses and the draft protocol live in [`PREREGISTRATION.md`](PREREGISTRATION.md).

> **In plain words**: we have not shown that the rules or the skills make an agent's work better. In older one-turn tests with a small model, putting a skill in the prompt scored slightly higher than unrelated text of the same length. When real agents chose skills themselves, scores did not rise and cost was `1.65x`. In later runs on five agents, rules plus skills cost `1.14x` to `1.51x` and solved no extra task.

> **Data status**: the first four charts show exploratory `dev` results from GPT-5.4 nano. The arm, per-skill, and non-inferiority charts use one fully judged `v4.5.3` run (`300` cases, `10` skills, `4` of them no longer in the catalog). Routing is from `v5.0.0`. The judge was compared with a second AI rater, not a person. The `test` split (`756` AB + `215` routing) is locked in [`cases/LOCK.json`](cases/LOCK.json) and has not been run.

---

## Visual Summary (`DEV BASELINE`)

<p align="center">
  <img src="../assets/benchmarks/ab_arms_trajectory.svg" alt="4-Arm Accuracy and Case-Type Breakdown" width="100%">
</p>

<p align="center">
  <img src="../assets/benchmarks/skill_lift_forest.svg" alt="Per-Skill Lift vs Length-Matched Placebo" width="100%">
</p>

<p align="center">
  <img src="../assets/benchmarks/routing_breakdown.svg" alt="Skill Routing Top-1 Breakdown and Confusions" width="100%">
</p>

<p align="center">
  <img src="../assets/benchmarks/calibration_and_safety.svg" alt="Judge Calibration and Safety Guards" width="100%">
</p>

<p align="center">
  <img src="../assets/benchmarks/skill_trigger.svg" alt="Skill opening by agent and task score by arm (PILOT)" width="100%">
</p>

---

## Pipeline Architecture

```text
mine_real_cases ──► cases lock (LOCK.json) ──► leakage check ──► run (4 arms / routing)
                                                                       │
visualize (4 SVGs + HTML Explorer) ◄── report (H1-H4) ◄── judge (cross-vendor) ◄──┘
```

| Module | Purpose |
| :--- | :--- |
| `precept_bench.probe` | Send one short prompt to every Model Proxy model to see which work; a dry run unless `--execute` is given |
| `precept_bench.smoke` | Run minimal end-to-end smoke check on two `dev` cases |
| `precept_bench.mine_real_cases` | Sample & sanitize real-world prompts (`dev`/`test` core skills) |
| `precept_bench.cases` | Lock (`LOCK.json`) and verify SHA-256 hashes; check that every case names a current skill |
| `precept_bench.leakage` | Measure n-gram prompt overlap against `skills/` and `rules/` |
| `precept_bench.run` | Execute budget-guarded `routing` or 4-arm `ab` runs (`ledger.sqlite` cache) |
| `precept_bench.judge` | Run single shuffled cross-vendor judge pass (`google/gemini-3.6-flash`) |
| `precept_bench.labeling` | Export Phase D calibration sheet and compute `Cohen's kappa` |
| `precept_bench.reviewer_html` | Generate offline single-file labeling studio (`reviewer.html`) |
| `precept_bench.report` | Compute H1–H4 + exploratory stats with blinding guard |
| `precept_bench.visualize` | Generate 4 Zen Minimalism SVGs + single-file HTML Benchmark Explorer |
| `precept_bench.agentic` | Agentic cost harness: multi-call agent runs on a pinned fixture app, graded by hidden tests; see [`AGENTIC.md`](AGENTIC.md) |
| `precept_bench.agentic.hosts` | No rules, rules, and rules + skills on installed agents (Codex, Antigravity, Pi, OpenCode), isolated from the installed Precept copy; `30` runs per host; see [`AGENTIC.md`](AGENTIC.md#host-comparison-no-rules-rules-rules--skills) |
| `precept_bench.agentic.host_trigger` | Which skill Claude Code opens for `53` short prompts; see [`AGENTIC.md`](AGENTIC.md#claude-code-in-depth) |
| `precept_bench.agentic.skill_eval` | Skill study: which `SKILL.md` an agent opens, compliance, and graded utility tasks (`skill_tasks/`), with spend caps; see [`AGENTIC.md`](AGENTIC.md#skill-evaluation-pilot) |
| `hard_tasks/` | `6` harder coding tasks with hidden tests and reference solutions; without Precept, Codex solves `5/6`, Claude Code `6/6`, and Pi `6/6`, so they are still too easy; see [`AGENTIC.md`](AGENTIC.md#harder-tasks-still-too-easy) |

---

## Setup & Auth

```bash
cd benchmarks
uv sync
uv run kaggle benchmarks init   # or: uv run kaggle benchmarks auth
uv run kaggle benchmarks quota --format json
```

## CLI Usage

1. Verify locked cases and prompt leakage:
   ```bash
   uv run python -m precept_bench.cases verify
   uv run python -m precept_bench.leakage --split test
   ```
2. Estimate API cost before spending quota:
   ```bash
   uv run python -m precept_bench.run --suite routing --split test --models fast --dry-run
   uv run python -m precept_bench.run --suite ab --split test --models fast --dry-run
   ```
3. Run evaluation (budget-guarded at `70%` of remaining daily quota, cached in `.tmp/benchmarks/ledger.sqlite`):
   ```bash
   uv run python -m precept_bench.run --suite routing --split dev --models fast
   uv run python -m precept_bench.run --suite ab --split dev --models fast
   ```
4. Judge AB responses in one shuffled batch and generate Markdown report:
   ```bash
   uv run python -m precept_bench.judge ../.tmp/benchmarks/runs/<timestamp>/results.jsonl
   uv run python -m precept_bench.report ../.tmp/benchmarks/runs/<timestamp>/results.judged.jsonl
   ```
5. Generate static SVGs and interactive offline HTML Explorer (`.tmp/benchmarks/report.html`):
   ```bash
   uv run python -m precept_bench.visualize \
     --ab ../.tmp/benchmarks/runs/<timestamp>/results.judged.jsonl \
     --routing ../.tmp/benchmarks/runs/<routing_timestamp>/results.jsonl \
     --calibration ../.tmp/benchmarks/labeling/calibration_result.json \
     --svg-dir ../assets/benchmarks \
     --html ../.tmp/benchmarks/report.html
   ```
   For `split=test`, pass `--unblind` only after all planned calls complete; otherwise `visualize` emits a blinded progress view only.

---

## Offline Tests & Lint

```bash
cd benchmarks
uv run ruff check precept_bench tests
uv run pytest -n 4 -q
```
