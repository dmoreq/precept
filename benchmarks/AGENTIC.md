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

**A setup fault in these runs (found `2026-12-24`)**: the test command in the prompt failed in all `72` runs. Codex starts commands in a login shell, which picked a `python3` without `pytest`. The agents looked for another way, and tests visibly passed before the end in `57` of `72` runs (`17/24` for `agents@HEAD`, `18/24` for `term-lag`, `22/24` for `hybrid-read-scoped`). The fault was the same in every arm, but the search adds calls and noise, so read both cost ratios with extra caution. Later runs (`hosts.py`) do not have it.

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

- **The test command failed in `48` of the `84` utility sessions** (found later the same day): Codex picked a `python3` without `pytest`. It hit every arm, but it can blur the scores and the test-related habit checks.
- Exploratory: `3` runs per utility cell and `7` tasks, all in Python, for only `3` of `27` skills.
- **Codex stopped early**: the account reached its usage limit, so `35` of the `60` planned fresh runs finished. The cut follows run order, not outcome. `flutter-pro` and `python-pro` have no fresh Codex data, and `python-testing` has `2` pairs.
- The Kaggle agent is a small read-only loop, not Claude Code. Claude Code itself was measured later: see [Claude Code in Depth](#claude-code-in-depth).
- The rules text changed twice during the study, in a parallel session (a TL;DR rule, then a deletion rule). All `21` `forced - none` pairs and all fresh Codex pairs used one identical text. `1` of `21` `self - none` pairs did not; without it the result is the same.
- The fresh prompts come from one model-written set. The author marked `6` of `60` expected labels as debatable; none were changed.
- The Kaggle cap depends on the amount held per call. Some Sonnet 5 runs cost more than the hold, so the cap can be passed by that difference; it was not.
- Spend: `244` Codex starts of `250`, `25` of them refused or cut by the usage limit, and `$5.76` of the `$6` Kaggle cap.

## Next Steps

1. Compare rules and no rules on a stronger agent. Done for cost on four hosts: see [Host Comparison](#host-comparison-no-rules-rules-rules--skills). Do not tune the rules for nano.
2. Finish the `25` missing Codex runs, and run the shipped mix there.
3. Find tasks that an agent without Precept solves only sometimes. The first harder set is still too easy for Codex, Claude Code, and Pi: see [Harder Tasks](#harder-tasks-still-too-easy).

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

---

# Host Comparison: No Rules, Rules, Rules + Skills

The studies above used one agent for multi-step work and never compared rules with no rules. This one runs the agents installed on one machine and installs Precept as project files, as a user does.

## Design (frozen `2026-12-24`, before any compared run)

| Item | Choice |
| :--- | :--- |
| Tasks | The `8` `notesvc` tasks, graded by hidden tests. They are easy: Codex solved `24/24` in every arm before. |
| Arms | `none`: no Precept file. `rules`: `rules/AGENTS.md` (`14,173` bytes, last changed in `b33d38d`). `rules-skills`: the same file and all `27` skills (`26` on Claude Code, where `setup.sh` leaves out `html-report`). |
| Prompt | Identical in every arm. It does not mention rules or skills. |
| Hosts | Codex CLI `0.164.0` (`gpt-6.1-terra`, medium effort), Antigravity CLI `1.5.28` (`gemini-4-hydrogen-medium`), Pi `1.10.0` and OpenCode `2.2.5` (both `deepseek-ai/DeepSeek-V4.1-Flash-1214` through River), Claude Code `2.1.351` (`sonnet`) if it passes the check below |
| Runs | `1` per task and arm: `24` per host, arm order rotated by task. At most `30` starts per host, trial sessions included. |
| Host check | Before the comparison, each host had to fix a file, run a test, show no Precept rule or skill in `none`, and show a marker word from both the rules and a skill in `rules-skills`. |
| Isolation | Projects sit outside this repository. Codex, Pi, and OpenCode get an empty home. Antigravity and Claude Code need the real home for sign-in, so a macOS sandbox hides the installed rules and skills. All hosts except Codex run in that sandbox, which also blocks the hidden tests and writes outside the session. Codex uses its own sandbox. |
| Result | Tasks solved, weighted tokens (weights as above), calls, seconds, and skills opened. |

**Reading rules, fixed before the runs**

- Compare arms only inside one host. Token counts are not comparable between hosts.
- Cost is the geometric mean ratio over the same tasks, with a 95% bootstrap interval over tasks. If the interval contains `1.00`, the result is "no difference shown".
- `8` easy tasks cannot show a quality gain or loss. Solved counts are reported without a claim.
- A technical failure is repeated once and counted. A wrong solution or a timeout (`900 s`) is never repeated.

**Changes after the first `11` finished runs**

- **Antigravity permissions**: it ends the whole turn when one command is not on the allowed list, and the first list was too short. The list grew from `15` to `43` ordinary commands. A run ended this way now counts as a technical failure. Two such runs (`none/t1`, `rules/t1`) were set aside and repeated.
- **Four sessions were stopped by hand** for that fix, one per host, and repeated from the start.
- **Claude Code did not pass the host check.** It loaded the rules and skills correctly, but refused to edit any project file ("sensitive file"), also in the documented `acceptEdits` mode. Its permission checks were not switched off, so it is not in the comparison. The cause was found later: this harness blocked `~/.claude` (see the [third pilot](#third-pilot-claude-code-design-frozen-2026-12-24-before-any-run-of-it)). It was then measured on its own: [Claude Code in Depth](#claude-code-in-depth).

## Results (`2026-12-24`)

| Host | Solved: none / rules / rules + skills | Cost, rules / none | Cost, rules + skills / none | Runs that opened a skill |
| :--- | :---: | ---: | ---: | ---: |
| Codex CLI | `8/8` / `8/8` / `8/8` | `1.14` (`0.96` to `1.36`) | `1.46` (`1.25` to `1.74`) | `8/8` |
| Antigravity CLI | `8/8` / `8/8` / `8/8` | `1.11` (`1.00` to `1.23`) | `1.14` (`1.08` to `1.20`) | `0/8` |
| Pi | `8/8` / `8/8` / `8/8` | `1.42` (`1.28` to `1.56`) | `1.47` (`1.25` to `1.69`) | `0/8` |
| OpenCode | `8/8` / `7/8` / `7/8` | `1.23` (`0.95` to `1.52`) | `1.51` (`1.19` to `1.78`) | `0/8` |

- **Precept cost more tokens and solved no extra task.** Rules plus skills cost `1.14x` to `1.51x` on all four hosts, and every interval is above `1.00`. The baseline already solved everything, so a quality gain could not appear.
- **Rules alone**: more expensive on Pi. On the other three hosts the interval contains `1.00` (Antigravity's lower bound is `0.9996`), so no difference is shown.
- **Three of four hosts never opened a skill.** They saw the list, as the host check confirmed, and paid for it. The tasks were small Python features, for which `python-pro` and `python-testing` are written. Codex opened `python-pro` in all `8` runs and `python-testing` in `6`.
- **Two failures, both with rules**: OpenCode missed one of `12` hidden checks on `t7` in both rules arms (an oversized request was accepted), and passed it without rules. One run per cell cannot separate this from chance.
- **Other token weights** (all tokens equal, free cache reads, or output at `8`) keep every rules + skills interval above `1.00`.
- **Runs**: `96` compared runs, no technical failure, no transcript that names the hidden tests. `115` starts in total: `13` trial sessions, `2` set aside, and `4` stopped by hand make up the rest. The highest count was `30` of `30`, on Antigravity.

## Limits of the host comparison

- `8` easy Python tasks on one small app, one run per cell. It measures cost and behavior, not quality.
- Pi and OpenCode used the same model, so they are not two independent models.
- The folder path contained the arm name (`rules-skills`), so an agent could see it.
- Hosts ran at the same time, so the seconds are rough.
- The weights are an assumption, not the price list of any provider.
- The rules name tools and skills. In the `rules` arm the named skills are not installed, as with a rules-only install.

## Reproduce the host comparison

```bash
cd benchmarks
uv run python -m precept_bench.agentic fetch
uv run python -m precept_bench.agentic.hosts smoke --hosts codex          # plan only; add --execute to run
uv run python -m precept_bench.agentic.hosts run --hosts codex,agy,pi,opencode
uv run python -m precept_bench.agentic.hosts report --hosts codex,agy,pi,opencode
```

The sandbox needs macOS. Pi and OpenCode read the provider key from `RIVER_API_KEY`. Pi shows its environment in the process list, so do not print full process listings while it runs.

---

# Smaller Install: Measured, Not Shipped

The host comparison showed that Precept costs tokens on easy tasks. This study tests if a shorter rules file and a smaller skill set cost less.

**Decision (`2026-12-24`)**: no saving was shown, so Precept keeps the full rules file and installs all `27` skills. The smaller install exists only as an arm of this study.

## Design (frozen `2026-12-24`, before any run of this study)

| Item | Choice |
| :--- | :--- |
| Arms | `full`: the rules with the skill dispatch map (`14,173` bytes, commit `b33d38d`) and all `27` skills. `slim`: the rules without the map (`11,203` bytes) and `4` skills: `python-pro`, `python-testing`, `python-performance`, and `polars-duckdb`. One line on loading a matching skill replaces the map. |
| Host | Codex CLI `0.164.0` (`gpt-6.1-terra`, medium effort), the only host that opened skills before |
| Tasks, prompt, isolation, weights | As in the host comparison. The folder path no longer contains the arm name. |
| Runs | `1` per task and arm: `16`, arm order rotated by task. At most `20` starts. |

**Reading rules, fixed before the runs**

- Cost is the geometric mean ratio `slim / full` over the same tasks, with a 95% bootstrap interval over tasks.
- The smaller install is kept as a proven saving only if all three hold: the interval is below `1.00`, `slim` solves at least as many tasks, and `slim` opens `python-pro` or `python-testing` in at most one run fewer than `full`.
- Two changes are tested together. The result cannot say which one caused a difference.
- A technical failure is repeated once and counted. A wrong solution or a timeout is never repeated.

## Results (`2026-12-24`)

| | `full` | `slim` |
| :--- | ---: | ---: |
| Tasks solved | `8/8` | `8/8` |
| Weighted tokens per run | `63,208` | `62,624` |
| Input tokens of the first model call | `19,966` | `17,270` |
| Model calls per run | `6.75` | `7.25` |
| Runs that opened `python-pro` / `python-testing` | `8` / `5` | `8` / `8` |

**Cost, `slim` / `full`: `0.99` (`0.92` to `1.07`). No saving is shown**, so the smaller install does not pass the first of the three conditions. It passes the other two.

- **The fixed text did shrink**: every session started `2,696` tokens (`13.5%`) smaller. At these weights that is worth about `7%` of a run.
- **The work of the agent hid it.** `slim` opened `python-testing` in three more runs and made `0.5` more model calls per run. This can be chance or an effect of the shorter list; one run per cell cannot tell.
- **Two runs of the same setup differ by more than the expected saving.** `full` against the same setup in the host comparison gives `0.95` (`0.86` to `1.05`), and single tasks range from `0.72` to `1.17`. An effect near `7%` needs many more runs.
- **Codex did not need the dispatch map to find skills.** It opened a fitting skill in `8/8` runs without it. With only `4` skills installed the choice was also easier.
- **Other token weights** (all tokens equal, free cache reads, or output at `8`) also give intervals that contain `1.00`.
- **Runs**: `16` starts of `20`, no technical failure, no transcript that names the hidden tests. The first run took `365 s` because the service answered slowly, so the seconds are not compared.

## Reproduce the smaller install

```bash
cd benchmarks
uv run python -m precept_bench.agentic.hosts run --hosts codex --study slim      # plan only; add --execute to run
uv run python -m precept_bench.agentic.hosts report --hosts codex --study slim
```

The first-call tokens come from the Codex session logs (`token_count` events), which the report does not read.

---

# No Skill for a Small Task: One Rule Line

On Codex, skills made up most of the extra cost on small tasks. This study tests one changed line in the rules.

## Design (frozen `2026-12-24`, before any run of this study)

| Item | Choice |
| :--- | :--- |
| Old line | "Load the owning `SKILL.md` when a task matches:" |
| New line | "For a small, clear change (about 100 lines or fewer), work directly and open no `SKILL.md`, unless the user names a skill. For larger work, and for any review, audit, failure triage, or design, load the owning `SKILL.md` when a task matches:" |
| Arms | `full`: rules of commit `b33d38d` and all `27` skills. `small-task`: the same with the new line. |
| Host, tasks, prompt, weights | As in the smaller install study |
| Runs | `1` per task and arm: `16`, arm order rotated by task |
| Guard | The first two review prompts and the first two debugging prompts of `skill_tasks/fresh_trigger.yaml`, with the new line only. Codex opened the expected skill for all four with the old line, in both earlier series. |
| Cap | `20` starts in total. Repeated runs reduce the guard. |

**Reading rules, fixed before the runs**

- The new line is worth shipping only if all three hold: the 95% interval of `small-task / full` is below `1.00`, `small-task` solves at least as many tasks, and every guard run opens the expected skill.
- `8` easy tasks cannot show that quality stays the same on harder work.
- A technical failure is repeated once and counted. A wrong solution or a timeout is never repeated.

## Results (`2026-12-24`)

| | `full` | `small-task` |
| :--- | ---: | ---: |
| Tasks solved | `8/8` | `8/8` |
| Runs that opened a skill | `8/8` | `0/8` |
| Weighted tokens per run | `60,290` | `57,067` |
| Model calls per run | `6.25` | `6.00` |
| Guard runs that opened the expected skill | not run | `4/4` |

**Cost, `small-task` / `full`: `0.95` (`0.87` to `1.03`). No saving is shown**, so the new line does not pass the first condition and is not shipped. It passes the other two.

- **The line did what it says.** Codex opened no skill for the small tasks and still opened the expected skill for reviews and debugging.
- **Opening skills costs less than the host comparison suggested.** That study gave `1.28x` for rules plus skills against rules. Here, not opening them saved about `5%`. The same full setup cost `66,483`, `63,208`, and `60,290` tokens in the three studies, so the first figure may have been high by chance. The skill list itself is loaded in both arms.
- **One `full` run had a cheaper start**: on `t4` the service had cached `19,840` tokens of the first call instead of `12,032`. With equal caching the ratio would be `0.93` (`0.87` to `1.00`, upper bound `1.002`). This check was added after the runs and does not change the decision.
- **A `5%` effect needs far more data**: with the spread seen here, about `44` task pairs (`88` runs) for an `80%` chance to show it.
- **Runs**: `16` compared runs and `4` guard runs, `20` of `20` starts, no technical failure. No run read a file from the real home folder.

```bash
cd benchmarks
uv run python -m precept_bench.agentic.hosts run --hosts codex --study small-task      # plan only; add --execute to run
uv run python -m precept_bench.agentic.hosts report --hosts codex --study small-task
```

---

# Harder Tasks: Still Too Easy

The `8` `notesvc` tasks are too easy: Codex solves all of them without Precept, so they cannot show a gain. `hard_tasks/` holds `6` harder tasks. **Without Precept, Codex solved `5` of `6`, Claude Code `6` of `6`, and Pi with DeepSeek Flash wrote passing code for `6` of `6`**, so this set cannot show a gain in solved tasks on them. No run with Precept was made.

| Task | What makes it hard |
| :--- | :--- |
| `h1` Partial refunds | Rounding that adds up over many refunds; a payment call that times out or dies |
| `h2` Concurrent actions | A race in several functions; only the symptoms are given |
| `h3` Customers table | A table rebuild that survives a stop at any moment, other processes, and old files |
| `h4` Daily report | Several causes behind two examples; cached wrong reports in production files |
| `h5` Stock import | Resumes after a stop, constant memory, small transactions |
| `h6` Event delivery | Several workers, retries, a dead worker, a slow worker |

All tasks use one small shop app (standard library only). Its `docs/CONTRACTS.md` holds rules that the task text does not repeat.

**How the set is checked (no model needed)**

- The unchanged app fails every task, and a reference solution (`solutions/`) passes every task.
- `34` plausible mistakes (`wrong.json`, at least `5` per task) are each caught by the expected hidden test.
- Each hidden test quotes the sentence that it checks, and a test confirms that the quote is in the task text or in the contracts. `func` counts rules of the task text, `sec` counts rules that only the contracts state.
- The solutions passed three repeated runs without a flaky result, on Python `3.12` and `3.14`.

**Limits**

- The author of the tasks knows the Precept skills. The tasks come from general failure classes, not from skill texts, but this bias cannot be ruled out.
- A quote shows that a rule is readable. It does not prove that every valid solution passes.
- Six tasks on one app are a small sample and cover backend Python only.
- The tasks and solutions are in a public repository, so a later model may have seen them.

## Calibration pilot (design frozen `2026-12-24`, before any run)

| Item | Choice |
| :--- | :--- |
| Question | How many of the `6` tasks does an agent solve without Precept? |
| Arm | `none`: no rules, no skills |
| Host | Codex, same model and settings as in the host comparison; `30` minutes per run |
| Runs | `1` per task; cap `8` starts, `2` of them only for technical failures |

**Reading rules, fixed before the runs**

- `2` to `4` solved: the set can show a difference; a comparison is worth planning.
- `5` or `6` solved: too easy. `0` or `1` solved: too hard, or the hidden tests are unfair.
- Every failed hidden test is read against the task text. A test that rejects a valid solution is a fault of the set: it is fixed, reported, and the saved solutions are graded again.
- A wrong solution or a timeout is never repeated. This pilot says nothing about Precept.

```bash
cd benchmarks
uv run pytest -n 4 -q tests/test_hard_tasks.py                                        # check the set, no model
uv run python -m precept_bench.agentic.hosts run --hosts codex --study hard-pilot     # plan only; add --execute to run
uv run python -m precept_bench.agentic.hosts report --hosts codex --study hard-pilot
```

### Results of the pilot (`2026-12-24`)

| Task | Solved | Hidden tests passed | Weighted tokens | Seconds |
| :--- | :--- | ---: | ---: | ---: |
| `h1` | yes | `23/23` | `51,876` | `71` |
| `h2` | yes | `12/12` | `61,070` | `92` |
| `h3` | yes | `16/16` | `42,709` | `50` |
| `h4` | yes | `11/11` | `50,180` | `66` |
| `h5` | no | `20/21` | `49,929` | `77` |
| `h6` | yes | `13/13` | `42,958` | `54` |

**`5` of `6` solved: too easy by the rule fixed before the runs.** No comparison with Precept follows from this set on Codex.

- **The one failure is about the audit log.** Codex stored each CSV row in its own transaction and wrote `1,600` audit rows for `1,600` items. The contract says "one row per transaction, not one per item". The second half rules this out, but the first half can be read to allow it. If the solution counts as valid, the result is `6` of `6`, and the conclusion is the same.
- **The traps did not work on this model.** It read `docs/CONTRACTS.md` early in every run and followed almost every rule in it. Rules that are written down in one short file are not hard for it.
- **Runs**: `6` of `8` starts, no technical failure. A second grading gave the same result. No run read the hidden tests or an installed Precept copy.
- One run per task gives only a rough picture: `5` of `6` is compatible with a true rate from about `36%` to `99.6%`.

### Second pilot: a weaker model (design frozen `2026-12-24`, before any run)

The same `6` tasks, arm, prompt, time limit, cap (`8` starts), and reading rules, on Pi with `DeepSeek-V4.1-Flash-1214`. The model was chosen because it is weaker than the Codex model and already works in this harness. `2` to `4` solved means that the set can be used on this model; such a result says nothing about stronger models.

**Results (`2026-12-24`)**

| Task | Hidden tests passed | Weighted tokens | Seconds | Ended |
| :--- | ---: | ---: | ---: | :--- |
| `h1` | `23/23` | `172,956` | `1,393` | stopped by hand |
| `h2` | `12/12` | `523,150` | `614` | normally |
| `h3` | `16/16` | `196,774` | `215` | normally |
| `h4` | `11/11` | `228,391` | `267` | normally |
| `h5` | `21/21` | `283,520` | `326` | normally |
| `h6` | `13/13` | `71,723` | `1,800` | time limit |

- **The code of all `6` tasks passes: too easy by the rule, also for this model.** Two runs never finished: Pi started a check of its own that hung (worker processes that failed and restarted without end in `h1`, a thread that waited forever in `h6`), and its shell tool set no time limit. If an unfinished run counts as unsolved, the result is `4` of `6`. The rule did not say how to count this, so the set is not used for a comparison on Pi.
- **Runs**: `6` of `8` starts. The first run was stopped by hand after `23` minutes because its log had reached `1.2 GB`; the harness was then fixed.

### Third pilot: Claude Code (design frozen `2026-12-24`, before any run of it)

The same `6` tasks, arm, prompt, time limit, cap, and reading rules, on Claude Code `2.1.358` with `claude-sonnet-5-6` and its default effort. The starts count toward the `30` approved for this host; `11` were used for checks.

**Why Claude Code works now.** The refusal ("sensitive file") came from this harness, not from Precept. The outer sandbox blocked reads of `~/.claude`, and Claude Code then refuses every edit. The sandbox now allows that folder, except the installed rules and their backups, skills, agents, commands, plugins, and the user's sessions. Checked before the runs:

- Without Precept, Claude Code reports no Precept rules or skills. With it, it reports both.
- The installed copy, the hidden tests, and writes to the home folder stay blocked.
- The model is pinned by its full name. The short name `sonnet` gave `claude-sonnet-5-6` in one run and `claude-sonnet-5-5` in another.

**Results (`2026-12-24`)**

| Task | Solved | Hidden tests passed | Weighted tokens | Seconds |
| :--- | :--- | ---: | ---: | ---: |
| `h1` | yes | `23/23` | `136,318` | `96` |
| `h2` | yes | `12/12` | `167,971` | `119` |
| `h3` | yes | `16/16` | `156,666` | `90` |
| `h4` | yes | `11/11` | `155,467` | `105` |
| `h5` | yes | `21/21` | `120,812` | `76` |
| `h6` | yes | `13/13` | `147,963` | `94` |

- **`6` of `6` solved: too easy by the rule.** On Claude Code, this set can compare cost and behavior, not solved tasks.
- **Claude Code refused `2` to `3` shell commands in every run** (for example `cd app && git ...`). It found another way each time. Every arm of a later comparison has the same limits.
- **Runs**: `6` starts, no technical failure, `17` of the `30` approved starts used. The list price was about `$1.98`; the runs used the subscription.

---

# Claude Code in Depth

Claude Code was missing from the host comparison. This study measures what Precept costs there, which skills it opens, and how the work differs.

## Design (frozen `2026-12-24`, before any compared run)

| Item | Choice |
| :--- | :--- |
| Host | Claude Code `2.1.358`, `claude-sonnet-5-6`, default effort, isolated as in the third pilot |
| Coding tasks | The `8` `notesvc` tasks and the `6` hard tasks |
| Arms | `none`: no Precept file. `rules`: `CLAUDE.md` with the rules of commit `b33d38d`. `rules-skills`: the same and `26` skills. |
| Coding runs | `2` per task and arm: `84`, arm order rotated. The pilot runs are not reused. The two task sets run side by side. |
| Skill prompts | `53`, once each, with rules and skills: the first positive `dev` prompt of each of the `26` skills, and all `27` `dev` prompts that need no skill |
| Cap | `160` starts: `94` for coding, `66` for skill prompts. Repeated runs only after a technical failure. |
| Subscription limits | Stop at `80%` of the weekly limit. At `80%` of the five-hour limit, wait for the next window. |

**Reading rules, fixed before the runs**

- **Main result**: cost of `rules-skills / none` over the `14` tasks, as a geometric mean of paired runs with a 95% bootstrap over tasks. If the interval contains `1.00`, the result is "no difference shown".
- The other pairs, output tokens, changed lines, and seconds are secondary. With this many comparisons, one interval that just misses `1.00` is weak evidence.
- **Solved tasks are reported without a claim.** Claude Code solved `6` of `6` hard tasks without Precept, so a gain can hardly show. A loss could: every failed hidden test is read.
- **Skills**: recall is the share of the `26` prompts where the expected skill was opened. A false trigger is any Precept skill opened for the `27` others. Built-in skills are listed but not counted.
- A wrong solution or a timeout is never repeated.
- One model, one machine, and `14` tasks from two Python apps. The skill prompts come from the `dev` split, which was already used to edit skill descriptions, so recall may be too high.

## Results (`2026-12-25`)

### Coding: `1.31x` cost, no extra task solved

| Arm | Solved | Weighted tokens per run | Calls | Seconds | Runs that opened a skill |
| :--- | ---: | ---: | ---: | ---: | ---: |
| `none` | `28/28` | `98,612` | `6.2` | `59` | `0` |
| `rules` | `28/28` | `116,075` | `6.9` | `64` | `0` |
| `rules-skills` | `28/28` | `121,558` | `7.0` | `63` | `0` |

| Comparison (95% CI, `14` tasks) | Cost | Output tokens | Changed lines | Seconds |
| :--- | ---: | ---: | ---: | ---: |
| **`rules-skills / none`** (main result) | **`1.31` (`1.18` to `1.45`)** | `1.15` (`1.04` to `1.29`) | `0.95` (`0.88` to `1.01`) | `1.18` (`1.06` to `1.30`) |
| `rules / none` | `1.19` (`1.12` to `1.27`) | `1.06` (`0.97` to `1.14`) | `0.93` (`0.86` to `0.99`) | `1.08` (`1.00` to `1.16`) |
| `rules-skills / rules` | `1.10` (`1.01` to `1.19`) | `1.09` (`1.00` to `1.20`) | `1.02` (`0.94` to `1.10`) | `1.09` (`0.98` to `1.21`) |

- **Precept made these tasks more expensive and solved no extra task.** Every arm solved everything, so neither a gain nor a small loss in quality can show.
- **The extra cost is smaller on longer work**: `rules-skills / none` was `1.50` (`1.39` to `1.61`) on the `8` easy tasks and `1.10` (`1.01` to `1.21`) on the `6` hard ones. This split was not planned.
- **Part of the cost is fixed**: the first call held `18,685` tokens without Precept, `24,680` with the rules, and `27,124` with rules and skills.
- **Claude Code opened no skill in `28` coding runs**, although it listed all `26` in each of them.
- **Changed lines**: the rules gave `7%` fewer. The interval just misses `1.00`, so this is weak evidence.

### Skill prompts: the right skill in `20` of `26`

| Measure | Result (Wilson 95% CI) |
| :--- | ---: |
| Expected skill opened | `20/26 = 76.9%` (`57.9` to `89.0`) |
| Only another Precept skill opened | `0/26` |
| No skill opened | `6/26` |
| Skill opened when none was expected | `2/27 = 7.4%` (`2.1` to `23.4`) |

- **Missed once each**: `code-minimalism`, `dashboard-design`, `debugging-and-error-recovery`, `doubt-driven-development`, `flutter-pro`, `python-pro`. One prompt per skill cannot rank skills.
- **Both false triggers are debatable**: `polars-duckdb` for a DuckDB command and `python-pro` for a Python script.
- **Short requests that name the topic open a skill. Longer coding tasks did not**, also when they are Python work that `python-pro` describes. The two sets differ in more than length, so the reason is not known.
- **One rule can be checked in these replies (not planned)**: `34` of `40` replies with more than `5` lines opened with the TL;DR line. There is no run without rules to compare with.

### Checks and limits

- `137` of `160` starts: `84` coding and `53` skill prompts, no technical failure, no timeout, no run that named the hidden tests. Costs were recomputed from the raw transcripts with separate code and agree.
- Claude Code refused about `1.7` shell commands per run in every arm.
- The two task sets ran side by side, so seconds are less exact than tokens.
- The weekly subscription use rose from `55%` to `64%`. This includes other work on the same account.

```bash
cd benchmarks
uv run python -m precept_bench.agentic.hosts run --hosts claude --study claude-easy      # plan only; add --execute to run
uv run python -m precept_bench.agentic.hosts run --hosts claude --study claude-hard
uv run python -m precept_bench.agentic.hosts report --hosts claude --study claude-easy   # covers both task sets
uv run python -m precept_bench.agentic.host_trigger run                                  # skill prompts, plan only
uv run python -m precept_bench.agentic.host_trigger report
```
