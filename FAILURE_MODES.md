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

## Candidate rules not adopted

| idea | why not | source |
| :--- | :--- | :--- |
| Formal math objective in the prompt | `nonhuman` measured `+15.6%` total cost and `12/16` vs `13/16` resolved on DeepSeek V4.1 Flash-1214 | `nagisanzenin/nonhuman`, `results/ablation_v13_math/RESULT.md` |
| Proactive mid-run restart or compaction | `nonhuman` measured `+26.9%` net cost, `4/5` runs worse | `nagisanzenin/nonhuman`, `results/ablation_clean_restart/RESULT.md` |
| Reply capped at 3 lines | Conflicts with `Adaptive Brevity` and the `eg` call disclosure rule | precept decision |
| At most 1 test per task | Conflicts with the regression-guard step in `debugging-and-error-recovery` | precept decision |

Precept has not reproduced the two measured ablations. The agentic harness in `benchmarks/AGENTIC.md` exists to measure them on precept's own kernel.
