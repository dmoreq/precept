# Failure modes

Each call-economy rule in `rules/AGENTS.md` removes work, so each can break a correct result in a few known ways. Every rule below has one guard. Add a row here before adding or changing a kernel rule.

| rule | how it can break a correct result | guard |
| :--- | :--- | :--- |
| Call batching: independent calls in one turn | A dependent call batched with its prerequisite runs on stale input | Only independent calls are batched; "Locate first ... then read only the needed line ranges" |
| Call batching: never re-read context | A file changed by an edit is treated as unchanged | The rule covers files and ranges "already in context"; an edited range is not the same range |
| Call batching: one edit call per file | One oversized edit fails and loses all changes to that file | None in the kernel: host edit tools report a failed edit, and the agent must retry it, not skip it (residual risk) |
| Quiet output: `-q`, `tail`, `head` | The decisive failing line is cut off | "never cut the decisive failing line" |
| Requirement-vs-diff check | An unmet requirement ships because the check was skipped | Check each requirement against the diff before the final reply, at no extra call |
| Contract preservation | Terse code renames fields or drops a case the spec names | "keep exact names, keys, error strings, and every case the spec names" |
| TL;DR Block: long replies open with the outcome | The summary overstates the body or hides a failed or skipped step; short replies gain filler | The line states the outcome only; replies of about 5 lines or fewer omit it; `Payload integrity` keeps negations |
| Deletion guard: no unconfirmed deletes | The agent stops to confirm files it created itself, or leaves requested deletions undone | Covers user-owned files, source, and deliverables only; an explicit request counts as consent; temp files and expired backups are exempt |
| Scoped direct-read bypass (`1–2` short files `<= 800` lines) | Model generalizes direct reads to skip `engram-first` on indexed repos or when caller/reuse lookups are needed (`0/24` `eg` probes, `1/24` `.engram` checks on unindexed `notesvc`) | Scoped explicitly to `with no caller/reuse lookup needed (and never skipping Compliance Gate checks when .engram/index.db exists)` |

## Candidate rules not adopted

| idea | why not | source |
| :--- | :--- | :--- |
| Formal math objective in the prompt | `nonhuman` measured `+15.6%` total cost and `12/16` vs `13/16` resolved on DeepSeek V4.1 Flash-1214 | `nagisanzenin/nonhuman`, `results/ablation_v13_math/RESULT.md` |
| Proactive mid-run restart or compaction | `nonhuman` measured `+26.9%` net cost, `4/5` runs worse | `nagisanzenin/nonhuman`, `results/ablation_clean_restart/RESULT.md` |
| "Use when ... even for one assert" description for `python-testing` | Opening rose `1/11` to `5/11` on fresh prompts, but one prompt newly opened `python-pro`, which the keep rule does not allow | `benchmarks/AGENTIC.md`, Skill Evaluation Pilot |
| "Skills First" section at the end of `rules/AGENTS.md` | No gain on `gpt-5.4-nano`: `1/28` against `0/28` | `benchmarks/AGENTIC.md`, rules follow-up |
| The same description pattern for `code-minimalism` | No gain: `4/12` before and after | `benchmarks/AGENTIC.md`, Skill Evaluation Pilot |
| Reply capped at 3 lines | Conflicts with `Adaptive Brevity` and the `eg` call disclosure rule | precept decision |
| At most 1 test per task | Conflicts with the regression-guard step in `debugging-and-error-recovery` | precept decision |
| Loop-redirect after 2 identical failures (with targeted read/print) | Dev single-turn screening (`gpt-5.4-nano`, `gemini-3.6-flash` judge): Routing `73.2%` (`< 74.6%` `v5.0.0` baseline), AB `-5.12 pp` vs `HEAD` (`77.1%` vs `82.2%`), `engram-first` `-16.7 pp` vs bare (`eg-039` `1.00->0.00`, `eg-040` switched `eg_callers` -> `read_file`); 2/2 independent peer reviewers rejected | precept dev screening (2026-12-20); `arXiv:2610.22732v1` §2.2 (72% successful runs repeat errors) |
| Hard 2-strike loop-break (stop and ask user) | `72%` (`36/50`) of eventually successful coding trajectories repeat an error signature; hard stop breaks the `>10%` false-positive ceiling | `TokenEconomizer` (`arXiv:2610.22732v1` §2.2) |
| Unscoped hybrid direct-read bypass (`<= 800` lines, bundled with minimalism) | Bundled 2 variables and conflicted with `engram-first` (dropped `engram-first` `+4.2 pp -> +0.0 pp`, AB `all_pass +0/-2`); split into `minimal-only` and scoped `hybrid-read-scoped` for isolated re-test | precept dev screening (2026-12-20) |
| Caveman prose compression mode | Real-world agentic output savings only `~8.5%` of output tokens (prose `<0.5%` of total session tokens) while hurting readability; conflicts with Contract preservation | JetBrains SkillsBench benchmark (2026); precept decision |
| Termination-lag addendum (`term-lag`) | Redundant with existing `Verify-and-Stop Invariant`; 72-run interleaved Codex benchmark (`notesvc`, `R = 3`, `24/24` solved) failed G2 (`cost_ratio 1.002`, 95% CI `[0.926, 1.092]`, `cost_per_solved_ratio 1.006`, `1h-cache 1.002`), raised mean calls (`6.58` vs `6.42`), moved `post_last_edit_calls` only `-0.04` (`1.29` vs `1.33`); 2/2 peer reviewers rejected | precept Codex benchmark (2026-12-20) |
| Minimal-only wording nudge (`minimal-only`) | Track 2 `dev` screening (`n=60` AB, `n=224` routing) split review: R1 rejected (`code-minimalism` `-2.8 pp`, leave-one-skill-out `+1.05 pp` CI `[-3.63, +6.05]`, 85% of lift from unedited `engram-first`), R2 flagged `cm-058` omitted `"parameterized sqlite3 queries"`; dropped pending any stronger evidence | precept dev screening (2026-12-20) |

Precept has not reproduced the two nonhuman ablations (formal math objective, mid-run restart). The agentic harness in `benchmarks/AGENTIC.md` measures rules on precept's own kernel.
