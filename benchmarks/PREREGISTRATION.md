# Pre-Registration: Precept Skill Benchmark (Locked)

> Status: **LOCKED** (tag: `prereg-v1`, release: `v5.0.0`, date: `2026-12-17`, `LOCK.json` SHA-256: `084739616f3c2fe1889b43bbfe532caa1d40a4b5490c047c71f115e687c717af`) — Locked after Phase D judge calibration (`Cohen's kappa = 0.7711 >= 0.70`), Phase E power analysis (`required_n_paired = 58`), and curation of 200 sanitized real-world Core 10 cases (`test` split: `816` AB = `600` Core 10 + `216` Non-core 18; `224` Routing; `leakage`: `dev 0.9%`, `test 1.9%`).

## 1. Hypotheses

- **H1 (Primary, Package-Wide)**: For each evaluated subject model, `skill_balanced_mean(D) > 0` where `D = score_skill - score_placebo` across all test items of the 28 skills.
  - Test: one-sided paired sign-flip permutation (`n_perm=10000`, `seed=20261216`) weighted inversely by per-skill sample count.
  - Multiplicity: Holm-Bonferroni across the 2 subject models (`alpha = 0.05`).
  - Interval: 95% two-stage cluster bootstrap CI (resample skills, then items).
- **H2 (Confirmatory, Core 10 Skills)**: For each `(skill, model)` pair in the 10 empirical Top-10 core skills (`code-review`, `engram-first`, `algorithm-optimization`, `codebase-minimalism`, `doubt-driven-development`, `code-minimalism`, `python-pro`, `tech-research`, `technical-reporting`, `python-testing`), `mean(D) > 0`.
  - Multiplicity: Holm-Bonferroni across 20 tests (`alpha = 0.05`, worst-case step `0.0025`).
  - Practical significance threshold: Holm-adjusted `p < 0.05` AND point estimate `>= +0.10` (+10 pp).
- **H3 (Routing)**: Overall Top-1 routing accuracy per model across all 28 skills, with 95% Wilson score CI. Gate: point estimate `>= 0.90`.
- **H4 (Non-Inferiority on Healthy Guards)**: Pooled across `healthy_guard` items, `score_skill - score_agents` has a one-sided 95% bootstrap lower bound `> -0.05` (-5 pp).

## 2. Sample Sizes (28-Skill Catalog)

- `n_core10_test`: **60 items/skill** (`40` blind synthetic + `20` sanitized real-world cases; `60 >= 58` required for `>= 80%` power).
- `n_noncore18_test`: **12 items/skill** (216 items total; exploratory, Benjamini-Hochberg FDR `q = 0.10`).
- `n_routing_test`: **8 items/skill** (224 items total across 28 skills: `3` positive, `2` near_miss, `3` negative_guard).

## 3. Exploratory Analyses

- `agents - bare` (kernel-only lift) and `skill - agents` (incremental lift over kernel).
- Per-skill exploratory results for the 18 non-core skills (BH FDR `q = 0.10`).
- Inter-model differences and token truncation rates.

## 4. Exclusions & Reliability

- **Exclusions**: Any item whose API or judge call fails after retries (`error` or `judge_error`) is excluded across all 4 arms for that model; excluded count is reported. Truncated responses (`output_tokens >= 0.95 * max_output_tokens`) are retained.
- **Reliability Substudy**: Randomly sample 10% of test items and re-run with `seed=1` and `seed=2`; report exact score agreement rate.

## 4b. Judge Calibration (Phase D) & `v5.0.0` `dev` Baseline

- **Protocol**: `n = 150` stratified `dev` responses (15 per Core 10 skill) evaluated via **Blinded High-Reasoning Agent Calibration** (`Gemini 4 Carbon`, blinded to `key.json`, arm, `skills/`, and `rules/`) against `google/gemini-3.6-flash` on `judge_criteria`.
- **Calibration Result**: Agreement = **`88.7%` (`133/150`)**, **`Cohen's kappa = 0.7711`** (`>= 0.70` gate **PASS**; `tp=74, tn=59, fp=10, fn=7`).
- **`v5.0.0` `dev` Baseline (`fast`)**: Routing Top-1 = `167/224 = 74.6%` (`95% CI [68.5%, 79.8%]`); compact `dev` AB regression check (`57/72` cached judge hits) confirmed `agents - bare` recovery (`python-pro`: `82.4%` vs `81.0%`, `code-minimalism`: `89.7%` vs `88.4%`, `code-review`: `95.0%` vs `83.3%`).

## 5. Pinned Parameters

- Subject models: `openai/gpt-5.4-nano-2026-03-17` (`fast`), `anthropic/claude-sonnet-5@default` (`frontier`) — selected from full Model Proxy probe on 2026-12-16 (7/41 working).
- Judge model: `google/gemini-3.6-flash` (non-preview Google flash, highest available version; cross-vendor, blinded to arm and system prompt).
- Judging protocol: All `split=test` AB responses are generated first (`score=null`, `judge=null`), then judged in **one single shuffled batch** (`seed=20261216`) using `precept_bench.judge` with the same pinned judge slug.
- Token caps: `routing=200`, `tool_trace=300`, `ab=2000`, `judge=600`.
- Inference: `temperature=0`, `seed=0`, `reasoning=None` (verified uniform across all 3 models).
- Code/rule revisions: git SHAs of `skills/`, `rules/AGENTS.md`, and `benchmarks/cases/LOCK.json` recorded at `prereg-v1` tag.
