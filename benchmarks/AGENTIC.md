# Agentic Cost Benchmark

Measures what a rules kernel costs and changes inside a multi-call agent loop. This is a separate study from the single-turn suite ([`PREREGISTRATION.md`](PREREGISTRATION.md)).

> **Status (`2026-12-20`)**: 72-run interleaved Codex benchmark complete (`notesvc`, `R = 3`, `24/24` solved on all arms, `0` contaminated, `0` security regressions). Promoted `hybrid-read-scoped` (`PROVISIONAL_KEEP`, 2/2 peer review); rejected `term-lag` (2/2 peer review). Claude Code `--bare` run remains unexecuted (needs `ANTHROPIC_API_KEY`).

## Why a second benchmark

The single-turn suite scores one-turn answers with a blinded judge. It does not record how many model calls a task needs or what the context re-reads cost. A study of agent cost ([`nagisanzenin/nonhuman`](https://github.com/nagisanzenin/nonhuman)) reports that calls and context growth dominate the bill, and that two plausible rules (a formal math objective, mid-run restart) raised cost. Precept needs its own measurement before it claims a cost effect.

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

**A failed gate before this run (disclosed `2026-12-24`)**: the automated `dev` screening had marked `hybrid-read-scoped` `REJECT_G4`, because routing was `164/224 = 73.2%`, below the `74.6%` of `v5.0.0`. The rules without the change scored the same `164/224`, so the change itself lost nothing, and it went on to this test. The cost interval crosses `1.00`, so a saving is not proven.

All 3 arms achieved exact slot balance (`mean = 35.5`, `mod-3 = {0: 8, 1: 8, 2: 8}`), `0` contaminated runs, and `0` infra failures.

## Pending Evaluations

| Track | Current Evidence | Missing Evidence | Next Command / Gate |
| :--- | :--- | :--- | :--- |
| **`agents@HEAD` vs `agents@v5.0.0`** | No multi-turn cost baseline yet | Whether `ce08a70` + promoted `hybrid-read-scoped` cut multi-turn cost vs `v5.0.0` | `uv run python -m precept_bench.agentic run --runner codex --runs-dir ../.tmp/benchmarks/agentic/runs_codex_v5 --specs agents@v5.0.0,agents@HEAD --runs 3 --order interleaved --execute` |
| **Indexed-repo replication** | `hybrid-read-scoped` passed `notesvc` (`PROVISIONAL_KEEP`, CI upper `1.024`) | Replication on a larger repo with `.engram/index.db` present to verify `Compliance Gate` adherence and tighten CI below `1.00` | Multi-repo fixture + `R >= 3` |

---

# Skill Evaluation Pilot

The studies above measure the rules kernel. This one measures the skills: does an agent open the right `SKILL.md` on its own, does it then follow it, and does the result improve?

## Design (frozen `2026-12-24`, before any measured run)

| Measure | Method taken from | What is recorded |
| :--- | :--- | :--- |
| **1. Trigger** | [Skill-Use](https://arxiv.org/abs/2608.04828), [Skills in the Wild](https://arxiv.org/abs/2604.04323) | Which `SKILL.md` files the agent opens. No judge model. |
| **2. Compliance** | [Skill-Use](https://arxiv.org/abs/2608.04828) (masked-skill check) | Code checks on the transcript and files. A check that the `none` arm already passes in `>= 2/3` of runs is dropped. |
| **3. Utility** | [SWE-Skills-Bench](https://arxiv.org/abs/2603.15401), [SkillsBench](https://arxiv.org/abs/2602.12670) | Hidden, executable, graded score from `0` to `1` on `7` tasks. |
| **4. Confusion** | [Skill-library scaling](https://arxiv.org/abs/2601.04748) | Wrong opens by pair, and recall after the confused neighbour is removed from the catalog. |

**Hosts.** Codex CLI `0.164.0` with its default model (`gpt-6.1-terra` at the time; the run records do not store it), medium effort, skills in `.agents/skills`, its own git root, empty `HOME`. A minimal read-only agent on the Kaggle Model Proxy (`kaggle_runner.py`) with `gpt-5.4-nano` and `claude-sonnet-5`. The Kaggle agent is not Claude Code. Every arm has `rules/AGENTS.md` in its system prompt unless stated.

**Trigger outcomes.** With an expected skill: `hit` (opened it), `wrong` (opened only others), `missed` (opened none). With no expected skill: `false_trigger` or `correct_none`. Recall is `hit / cases with an expected skill`. Intervals are Wilson 95%.

| Stage | Cases | Runs |
| :--- | :--- | ---: |
| Dev, `gpt-5.4-nano`, with and without rules | all `214` `dev` routing prompts | `428` |
| Dev, `claude-sonnet-5` | first `positive` prompt per skill | `27` |
| Weak group, Codex | its `dev` prompts, `2` runs each | `<= 96` |
| Neighbour removed, `gpt-5.4-nano` | weak-group prompts whose skill had a wrong open | `<= 48` |
| Utility and compliance, Codex | `7` tasks x `4` arms x `3` runs | `84` |
| Fresh prompts, old and new `description` | `10` per weak skill on nano, `5` on Codex, `2` on Sonnet 5 | `<= 204` |
| Regression after edits, `gpt-5.4-nano` | all `214` `dev` prompts | `214` |

*Amendment, before any outcome was read*: Sonnet 5 cost about `$0.07` per run, not the `$0.02` seen in the smoke test. The Sonnet samples were cut from `81` to `27` dev prompts and from `5` to `2` fresh prompts per skill. `15` other Sonnet runs had already finished; they are reported in the results but not used to choose the weak group.

*Amendment, after the dev results and before any fresh-prompt result*: with rules in the prompt, nano opened a skill in only `3/187` cases, so it cannot show a gain. The fresh prompts and the regression run therefore use nano without rules. Sonnet 5 fresh runs stop after `2` tool rounds. The neighbour test moved from nano (no wrong open to test) to the one prompt that Codex sent to a neighbour in both runs.

*Amendment, after the fresh results*: one nano run of the shipped mix on the `60` fresh prompts was added, because reverting two edits left a combination that no run had covered. It did not change any decision.

Caps: `250` Codex runs and `$6` of Kaggle quota, counted by `skill_eval.Budget`.

**Decision rules.**
- *Weak group*: at most `6` skills with the lowest `dev` recall pooled over nano (with rules) and Sonnet 5, and below `80%`.
- *Edit*: change only `description`, once. A separate author writes the fresh prompts from the skill body before any edit exists.
- *Keep an edit* when, on fresh prompts pooled over hosts, recall rises and wrong opens plus false triggers do not, and when the edited skill does not take more `dev` prompts from other skills than it gives back. Otherwise revert it.
- *Utility*: report the mean paired difference with a task-clustered bootstrap interval. `3` runs per cell cannot label a skill helpful or harmful, so no such label is given.

**Utility arms.** `none` (rules only), `placebo` (rules plus the length-matched skill from `placebo_map.yaml`), `self` (all skills installed, the agent decides), `forced` (the target skill body in the prompt).

The locked `test` split is not run or read.

## Results (`2026-12-24`)

![Skill opening by agent and task score by arm](../assets/benchmarks/skill_trigger.svg)

### 1. Trigger: the common failure is opening no skill

| Host and prompts | Expected skill opened | Wrong skill | No skill | False trigger |
| :--- | ---: | ---: | ---: | ---: |
| `gpt-5.4-nano`, rules in prompt, `214` dev | `3/187 = 1.6%` (CI `0.5` to `4.6`) | `0` | `184` | `0/27` |
| `gpt-5.4-nano`, no rules, `214` dev | `34/187 = 18.2%` (CI `13.3` to `24.3`) | `7` | `146` | `0/27` |
| `claude-sonnet-5`, rules, `27` dev positives | `21/27 = 77.8%` (CI `59.2` to `89.4`) | `1` | `5` | n/a |
| Codex, rules, `41` dev prompts of the `6` weakest skills, `2` runs each | `58/82 = 70.7%` | `2` | `22` | `0/12` |

- **The rules file lowered skill opening on nano**: `-16.6 pp` against the same prompts without rules (`3` gains, `34` losses, one-sided sign-flip `p <= 0.0001`). This was not tested on Codex or Sonnet 5. The two prompts also differed in one opening line; the [follow-up](#follow-up-which-rules-suppress-skill-opening) separates the two effects.
- **Weak group by the frozen rule**: `code-minimalism`, `code-review`, `debugging-and-error-recovery`, `flutter-pro`, `python-pro`, `python-testing`. On Codex the lowest were `python-pro` (`5/14`) and `python-testing` (`5/10`); `code-review` reached `12/12`.
- **Sonnet 5 sample**: with the `15` extra runs that had finished before the cut (`8/15`), the total is `29/42 = 69.0%`.
- **Typical misses**: one-snippet edits, yes/no advice, and "am I done?" questions. Missed prompts are not shorter than the others.
- **Defect found**: `dashboard-design`, `design-system`, and `ux-critic` had a broken closing frontmatter fence since `v5.0.0`, and Codex refused to load them. The files are fixed. `tests/test_skills_schema.py` now rejects this form. All runs above use the fixed files.

### 2. Utility: no measurable gain, `1.65x` cost

`84` Codex runs, `0` excluded.

Cost is weighted tokens (cache reads count `0.1`, output counts `5`), as the mean of paired ratios.

| Arm | Mean score | Cost against `none` | Target skill opened |
| :--- | ---: | ---: | ---: |
| `none` | `0.939` | `1.00x` | n/a |
| `placebo` | `0.945` | `1.10x` | n/a |
| `self` | `0.939` | `1.65x` | `21/21` |
| `forced` | `0.944` | `1.65x` | in prompt, and opened again in `19/21` |

| Paired difference (`21` pairs) | Score | 95% CI, clustered by task |
| :--- | ---: | ---: |
| `forced - none` | `+0.5 pp` | `-2.3` to `+3.1` |
| `forced - placebo` | `-0.1 pp` | `-2.9` to `+3.0` |
| `self - none` | `-0.0 pp` | `-2.7` to `+1.9` |

The baseline already scores `0.94`, and both debugging tasks score `1.0` in every arm. Every review run in every arm found all `5` seeded defects; review scores differ only by extra findings, and some of those are valid. The tasks are too easy to show a gain, so this is not proof that the skills are useless. The cost is real: raw tokens rose `1.9x`, and weighted cost on review tasks rose `2.1x` to `2.2x`.

### 3. Compliance: skills change format and habits more than results

Checks that `none` already passed were dropped, which removed every "avoid" check. Remaining "must" checks passed: `none` `7/39`, `placebo` `6/39`, `self` `13/39`, `forced` `17/39`. Severity labels in reviews (`4/9` to `9/9`) explain `5` of the `6` extra passes in `self` and `5` of the `10` in `forced`.

### 4. Confusion: rare, and the rules file is part of it

One prompt went to a neighbour in both Codex runs: a flaky test under `pytest -n 4` opened `debugging-and-error-recovery`, not `python-testing`. With that neighbour removed, `3/3` runs opened `python-testing`. All `3` first tried to open the removed skill, because the dispatch table in `rules/AGENTS.md` still names it. For this prompt, Codex used that table as well as the descriptions.

### 5. One round of description edits

Six descriptions were rewritten to start with the situation ("Use when ...") and to say that snippets and quick questions count. Old and new versions ran side by side on `60` prompts written before the edits.

| Host | Pairs | Expected skill opened, old to new |
| :--- | ---: | ---: |
| Codex | `17` | `12` to `17` |
| `claude-sonnet-5` | `12` | `5` to `9` |
| `gpt-5.4-nano`, no rules | `54` | `2` to `14` |
| **Pooled** | `83` | **`19` (`22.9%`) to `40` (`48.2%`)** |

Averaged per prompt, the gain is `+21.9 pp` (95% CI `+10.5` to `+34.3`). Wrong opens fell from `2` to `1`. The frozen rule was then applied to each edit:

| Skill | Opened, old to new | Wrong opens | Decision |
| :--- | ---: | ---: | :--- |
| `code-review` | `5` to `12` of `16` | `0` to `0` | keep |
| `debugging-and-error-recovery` | `3` to `5` of `12` | `1` to `0` | keep |
| `python-pro` | `0` to `3` of `10` | `0` to `0` | keep, no Codex data |
| `flutter-pro` | `2` to `3` of `9` | `1` to `0` | keep, weak evidence, no Codex data |
| `python-testing` | `1` to `5` of `11` | `0` to `1` | **reverted**: one new wrong open, to `python-pro` |
| `code-minimalism` | `4` to `4` of `12` | `0` to `0` | **reverted**: no gain |

- **The table covers `70` of the `83` pairs.** The other `13` expect a skill that was not edited, and they also rose, `4` to `8`. Part of the pooled gain is therefore indirect or noise.
- **The rule charges a wrong open to the expected skill.** Here the edited `python-pro` took the `python-testing` prompt, so the edit to `python-testing` may not be at fault.
- **Dev did not confirm the gain on nano**: the six skills stayed at `1/51`. Over all `187` dev prompts with an expected skill, opening went from `34` to `36` (`16` gains, `14` losses). No edited skill took a prompt that another skill had won.
- **The shipped mix** (four edits kept, two reverted) opened the expected skill in `12/54` fresh prompts on nano without rules, against `2/54` for the old text and `14/54` for all six edits. It had `2` wrong opens, as many as the old text. One is new: a `python-testing` prompt opened `debugging-and-error-recovery`, whose edit was kept. The mix was not run on Codex or Sonnet 5.

## Follow-Up: Which Rules Suppress Skill Opening?

### Design (frozen `2026-12-24`, before any run)

Host: the Kaggle agent with `gpt-5.4-nano`, current skills. Cap: `$1` above the pilot spend.

- **Round 1, discovery**: the `34` dev prompts where nano opened the right skill without rules. Eight system prompts, one run each: no rules, all rules, each of the five numbered sections of `rules/AGENTS.md` alone, and an unrelated license text cut to the same byte length (`13,849`). These prompts were picked because they were hits, so the fresh no-rules run is the reference, not `34/34`.
- **Suppressor rule**: a text suppresses opening when its paired drop against no rules has one-sided sign-flip `p < 0.05` after Holm correction over the six partial texts (five sections and the license).
- **Round 2, confirmation**: `28` other prompts (`16` dev, `12` fresh) that nano opened correctly at least once without rules. It compares no rules, all rules, all rules without the suppressors, and at most two small wording changes to the rules, `2` runs each. A change is worth proposing when it beats all rules with one-sided `p < 0.05` after Holm, clustered by prompt.
- `rules/AGENTS.md` itself is not changed by this study.

*Amendment, after round 1 and before round 2*: every partial text met the suppressor rule, the license included, so "all rules without the suppressors" would be no rules at all. Round 2 removes only section 3, the strongest one, and tests one wording change: a short section placed last, next to the host's skill list. Runs cost `$0.0022`, not `$0.0017`, so each arm gets `1` run per prompt. Two controls were added. The no-rules prompt is the only one that starts with "You are a helpful coding assistant.", so the title of the rules file alone is run on the `34` discovery prompts. The wording change is also run on the `27` dev prompts that need no skill.

*Amendment, after round 2*: two more arms put the assistant line in front of the rules, to separate the two effects.

### Results

**Round 1** (`34` prompts, `1` run each, one-sided `p` against no rules, Holm over the six partial texts):

| System prompt before the skill list | Bytes | Right skill opened | Holm `p` |
| :--- | ---: | ---: | ---: |
| Assistant line only (no rules) | `35` | `22/34` | reference |
| All rules | `13,849` | `1/34` | n/a |
| Section 1, working style | `3,571` | `9/34` | `0.002` |
| Section 2, project behavior | `1,630` | `5/34` | `0.001` |
| Section 3, code quality | `3,421` | `0/34` | `0.001` |
| Section 4, safety | `2,457` | `2/34` | `0.001` |
| Section 5, skill dispatch map | `3,270` | `10/34` | `0.002` |
| Unrelated license text | `13,849` | `7/34` | `0.001` |
| Rules title only (control, round 2) | `125` | `11/34` | n/a |

**Round 2** (`28` other prompts, `1` run each):

| System prompt before the skill list | Right skill opened |
| :--- | ---: |
| Assistant line only (no rules) | `13/28` |
| All rules | `0/28` |
| All rules without section 3 | `0/28` |
| All rules plus a last section "Skills First" | `1/28` (and `0/27` false triggers) |
| Assistant line, then all rules | `2/28` |
| Assistant line, then all rules without section 3 | `0/28` |

- **The effect is real.** It held on the second prompt set, and it stayed when the assistant line was kept: `13/28` to `2/28` (`1` gain, `12` losses, `p = 0.002`).
- **The pilot comparison mixed two changes.** Its no-rules prompt had the assistant line and its rules prompt did not. Dropping that line alone cost half of the hits in round 1 (`22` to `11`, `p = 0.004`).
- **No single section is the cause.** Unrelated text lowers opening too. Against the title-only control, sections 3 and 4 lower it further (`11` to `0` and `2`, Holm `p = 0.005` and `0.012`); this comparison was not planned. Taking section 3 out of the full rules did not help.
- **An explicit reminder did not help either.** No wording change met the rule for a proposal, so none is proposed.
- **Nano mostly stops exploring.** With all rules it used any tool in `9/34` prompts, against `32/34` without rules.
- **Rules version**: these runs used the `13,849`-byte file. `v5.0.3` later added two rules (`14,173` bytes), which were not measured.
- **Scope**: one small model in a minimal agent. In the pilot, Sonnet 5 opened the right skill in `21/27` prompts with all rules present, so this is not evidence that the rules block skills on stronger models. It does show that nano is a poor host for testing skill opening with a long system prompt.
- **Spend**: `$0.98` of the `$1` cap, `0` failed runs.

## Lessons

1. **Test that skills load in the real agent.** Our own schema test accepted a file that Codex refused.
2. **Measure opening before content.** A skill that is not opened cannot help. With our rules in the prompt, nano opened none in `184` of `187` cases.
3. **Descriptions that name the situation and include small requests were opened more often on fresh prompts**, for most skills but not all. The two changes were not tested separately.
4. **A rules file and a skill catalog interact.** Test them together. The dispatch table can point to a skill that is not installed.
5. **Compare with a placebo and with cost.** Without them, the compliance gain would look like a quality gain.
6. **Use harder tasks.** A baseline near `0.94` hides both benefit and harm.

## Limits

- Exploratory: `3` runs per utility cell and `7` tasks, all in Python, for only `3` of `27` skills.
- **Codex stopped early**: the account reached its usage limit, so `35` of the `60` planned fresh runs finished. The cut follows run order, not outcome. `flutter-pro` and `python-pro` have no fresh Codex data, and `python-testing` has `2` pairs.
- The Kaggle agent is a small read-only loop, not Claude Code. Claude Code itself was not measured.
- The rules text changed twice during the study, in a parallel session (a TL;DR rule, then a deletion rule). All `21` `forced - none` pairs and all fresh Codex pairs used one identical text. `1` of `21` `self - none` pairs did not; without it the result is the same.
- The fresh prompts come from one model-written set. The author marked `6` of `60` expected labels as debatable; none were changed.
- The Kaggle cap depends on the amount held per call. Some Sonnet 5 runs cost more than the hold, so the cap can be passed by that difference; it was not.
- Spend: `244` Codex starts of `250`, `25` of them refused or cut by the usage limit, and `$5.76` of the `$6` Kaggle cap.

## Next Steps

1. Compare rules and no rules on Codex or Sonnet 5, with the same opening line in both prompts. Do not tune the rules for nano.
2. Finish the `25` missing Codex runs, and run the shipped mix there.
3. Replace the utility tasks with harder ones before any claim about skill benefit.

## Reproduce

```bash
cd benchmarks
uv run python -m precept_bench.agentic.skill_eval trigger --host codex --label <name> --cases skill_tasks/fresh_trigger.yaml --per-skill 5
uv run python -m precept_bench.agentic.skill_eval utility --report
uv run python -m precept_bench.agentic.skill_eval report nano-rules nano-norules codex-weak-dev
uv run python -m precept_bench.agentic.skill_eval compare \
  --old codex-fresh-baseline,sonnet-fresh-baseline,nano-fresh-baseline \
  --new codex-fresh-edited,sonnet-fresh-edited,nano-fresh-edited
uv run python -m precept_bench.agentic.skill_eval chart --svg ../assets/benchmarks/skill_trigger.svg
```

The follow-up uses the same command with `--no-rules`, `--rules-parts 1,2,4,5`, or `--rules-file FILE`.

`trigger` and `utility` print the plan only; add `--execute` to spend quota. `report`, `compare`, and `chart` read the run records in `.tmp/benchmarks/`, which git ignores.
