# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [5.0.4] - 2026-12-28

### Added
- **Tech & Approach Selection Gate (`rules/AGENTS.md` §2) & `tech-research` tracks**: Requires evaluating `>= 3` structurally distinct, viable options across `Tech`, `Academic`, or `Hybrid` tracks before adding external dependencies, choosing unestablished algorithms/approaches, or replacing stack components (keeping `Architecture Ownership` unranked for open product/system-architecture trade-offs). Adds `skills/tech-research/references/academic-literature-lookup.md`, Hard-Constraint Pass/Fail Gate, reversal triggers, reversibility-tiered decision authority, and invariant test `test_tech_approach_selection_gate_and_research_tracks`.
- **Claude Code study (`hosts --study claude-easy`, `claude-hard`, `host_trigger`)**: On `14` coding tasks, rules plus skills cost `1.31x` (`1.18` to `1.45`) and solved no extra task (`28/28` in every arm); no coding run opened a skill. On `53` short prompts, Claude Code opened the expected skill in `20/26` and an unneeded one in `2/27`.
- **Harder coding tasks (`benchmarks/hard_tasks/`)**: `6` tasks on one shop app, with hidden tests, reference solutions, and `34` plausible mistakes that the tests must catch. Without Precept, Codex solved `5/6`, Claude Code `6/6`, and Pi `6/6` in a pilot (`hosts --study hard-pilot`), so the set is still too easy to show a gain.
- **Study of a smaller install (`hosts --study slim`)**: Rules without the skill dispatch map plus `4` skills, against the full install, on Codex. Both solved `8/8`; cost `0.99x` (`0.92` to `1.07`), so no saving is shown and the smaller install is not shipped.
- **Study of one rule line (`hosts --study small-task`)**: "Open no skill for a small change" stopped Codex from opening skills on small tasks (`8/8` to `0/8`) and kept them for reviews and debugging (`4/4`). Cost `0.95x` (`0.87` to `1.03`), so no saving is shown and the line is not shipped.
- **Host comparison (`precept_bench.agentic.hosts`)**: Runs the same `8` coding tasks with no rules, rules, and rules + skills on installed agents. On Codex, Antigravity, Pi, and OpenCode, rules + skills cost `1.14x` to `1.51x` in weighted tokens and solved no extra task (`31/32` against `32/32`). Three of the four agents never opened a skill. Claude Code did not pass the host check. The tasks are too easy to judge quality.
- **Skill evaluation pilot (`precept_bench.agentic.skill_eval`)**: Measures which `SKILL.md` an agent opens, whether it follows it, and whether results improve, on Codex CLI and a read-only Kaggle agent. Includes `7` graded tasks, `60` fresh prompts, spend caps, and a chart. Results and limits are in `benchmarks/AGENTIC.md`.
- **Rules follow-up (`skill_eval trigger --rules-parts`, `--rules-file`)**: Tests which rules text stops `gpt-5.4-nano` from opening skills. No single section is the cause; `rules/AGENTS.md` is unchanged.

### Changed
- **Skill descriptions**: `code-review`, `debugging-and-error-recovery`, `flutter-pro`, and `python-pro` now start with the situation and cover snippets and quick questions. Two similar edits (`code-minimalism`, `python-testing`) failed the keep rule and were reverted.

### Removed
- **`visualize --ab-extra`**: It mixed a partly judged run into the chart totals.

### Fixed
- **Benchmark HTML report print CSS & kernel byte cap (`benchmarks/precept_bench/visualize.py`, `ablations.py`)**: Updated `@media print` to expand closed `<details>` via `details:not([open])::details-content` (matching `check_html_report.py`), and raised `KERNEL_BYTE_CAP` from `14,336` B to `15,360` B (`15.0 KiB`) to accommodate the new selection gate.
- **`precommit-initialization` gate scripts**: The three bash scripts used Makefile-style `$$` and did not parse. The write-path pattern had an unclosed group, so `grep` failed and the gate passed on every input; a `grep` error now exits `2`. `tests/test_embedded_scripts.py` parses and runs the embedded scripts.
- **`html-report` print and dark theme**: Closed `<details>` stayed hidden in print; the scaffold now uses `::details-content` and the validator requires it. The scaffold hardcoded `data-theme="light"`, so the OS dark theme never applied. The attribute is now optional (absent follows the OS), the validator rejects unknown values, and the OS dark theme stays out of print.
- **`flutter-pro` CI**: `flutter test --randomize-ordering-seed` does not exist and failed the job; the flag is `--test-randomize-ordering-seed`.
- **Claude Code in the host harness**: The sandbox blocked `~/.claude`, so Claude Code refused every edit. It now passes the host check, and its model is pinned to `claude-sonnet-5-6`. A timeout now stops everything that an agent started, and Pi's progress events no longer fill the log.
- **Undisclosed setup fault in earlier Codex runs (`benchmarks/AGENTIC.md`)**: The test command in the prompt failed in all `72` rules runs and in `48` of `84` skill sessions, because Codex picked a `python3` without `pytest`. The page now says so.
- **Installer lost user rules (`setup.sh`)**: Text above the first `##` section is now kept under `## Custom Rules`; before, it was dropped. The installer says when it replaces Precept sections. New backups get the current date, so `clean-backups.sh` no longer treats them as expired. An unmanaged skill named `aw-first` is no longer deleted.
- **Claude Code quick start (`README.md`)**: `--project` installs to `.agents/skills`, which Claude Code does not read. The page now points to `--host claude`, and says that the `code-review` skill replaces the built-in `/code-review`.
- **`flutter-pro`**: Two lint names had wrong capitals and two lints were deprecated. The router example decoded a parameter twice, a failed optimistic update was not undone, `Isolate.run` does not work on web, and the test harness missed a Riverpod 3 import. The CI file now has the code generation and obfuscated release steps that the skill promised.
- **`rust-pro`**: PyO3 0.26 renamed `allow_threads` to `detach`. The skill now says which `clippy` settings turn on the complexity and nesting checks.
- **Power claim (`benchmarks/PREREGISTRATION.md`)**: `80%` power at `58` items ignored the Holm correction. The draft now gives power for two measured or assumed spreads.
- **Missing results**: `README.md` now reports the `n=20` rules checks, the harm margin without retired skills, the shipped description set (`12/54` on nano), and what was never measured. `AGENTIC.md` discloses a routing gate that `hybrid-read-scoped` failed. `COMPARISON.md` corrects the `nonhuman` license and the `superpowers` evaluation entry.
- **Wrong and mismatched benchmark claims**: `README.md`, `COMPARISON.md`, and `PREREGISTRATION.md` said that the shorter rules file eliminated regressions. The check compared unequal sets of cases; on matched cases two of three skills are still lower. The README now says that better results are not proven, and gives intervals and the results without retired skills.
- **Benchmark charts**: All `v4.5.3` figures now come from one fully judged run, so charts and tables agree (`+3.37 pp`, not `+5.57 pp`). Retired skills are marked `OLD`, and the judge's second rater is labelled as an AI model, not `Human`.
- **`precept_bench.probe`**: `--help` no longer starts paid calls. The probe is a dry run unless `--execute` is given.
- **Skills that Codex could not load**: `dashboard-design`, `design-system`, and `ux-critic` had `---` on the same line as `date_added` since `v5.0.0`. Reinstall with `./setup.sh` to get the fix. `tests/test_skills_schema.py` now requires the closing fence on its own line.

## [5.0.3] - 2026-12-24

### Added
- **`precept_bench.cases verify`**: Checks locked hashes, checks that every case names a current skill, and prints case counts per suite. The README already documented this command.
- **TL;DR Block (`rules/AGENTS.md` §1)**: Replies longer than about 5 lines open with a one-line outcome in the user's language. The response-language protocol removal on 2026-10-29 had also dropped the earlier TL;DR rule; an invariant test now guards it.
- **Deletion guard (`rules/AGENTS.md` §4)**: Restored the ban on deleting user-owned files, project source, or final deliverables without an explicit request or confirmation. The `v5.0.0` compression had dropped it; an invariant test now guards it.

### Changed
- **`benchmarks/PREREGISTRATION.md` for the `27`-skill catalog**: Updated in place as the single current protocol (Core 9, `756` AB + `215` routing `test` cases). It is a draft until its commit is tagged `prereg-v2`; the `28`-skill protocol and its cases stay available at tag `prereg-v1`.

### Removed
- **Dead benchmark code**: The unused `tool_trace` case kind and `tool_call_equals` check, `visualize --ab-v5-check`, inline judging in `run_skill_arm_case` (`precept_bench.judge` owns it), the duplicate `score_det` field, and unread `AblationSpec` metadata.
- **Duplicate skill guidance**: `code-minimalism/references/gitignore-optimization.md` merged into `deprecation-migration/references/ignore-rule-audit.md`, and checklists or tables that repeated their own `SKILL.md` in nine reference files (`64 -> 63` references).
- **Duplicate tests**: Two invariant tests and repeated assertions already covered elsewhere (`80 -> 78` repository tests). `tests/test_skills_schema.py` now requires PyYAML, which CI already installs.
- **`legacy` benchmark split (`benchmarks/cases/dev/legacy/`)**: `4` pilot files for the `44`-skill catalog. `precept_bench.smoke` now uses two locked `dev` cases (`cr-033`, `cr-r-002`).
- **`precept_bench.split_cases`**: One-time `prereg-v1` splitter whose input directory no longer exists; a rerun would overwrite locked case files.
- **`GATE_NONINFERIORITY_MARGIN`**: Unused duplicate of the `noninferiority()` default margin.

### Fixed
- **Contradictory skill guidance**: `html-report` documents all `13` presets its validator accepts, `spec-driven-design` states `4` or `7` lenses everywhere, `precommit-initialization` stacks share one Ruff version and baseline hook set, `design-system` display weights and `dashboard-design` KPI counts match across files, and the `flutter-pro` Riverpod example uses the 3.x API.
- **Benchmark harness after the `engram-first` migration**: `run --suite ab` no longer fails with `FileNotFoundError`. Removed the `engram-first` case files and three routing cases that expected a skill outside this repository, and regenerated `placebo_map.yaml`. Unknown skills now stop a run before any model call.
- **Stale lock entries**: `cases lock` drops entries whose file no longer exists (`34` were left from the `44 -> 28` consolidation).

## [5.0.2] - 2026-12-23

### Removed
- **`engram-first` skill (`skills/engram-first/`)**: Migrated to the companion `engram` repository (`engram/skills/engram-first/SKILL.md`) as the single canonical owner, mirroring the `colab-operator` migration (`v4.5.1`). Synced the `v5.0.1` `hybrid-read-scoped` bypass, contrastive `Not for ...` frontmatter boundary, and portable `eg --help` CLI hint upstream.
- **Installer flags (`setup.sh`)**: Removed `WITH_ENGRAM`, `is_engram_skill()`, `--with-engram` / `--without-engram` (and legacy `--with-aw`/`--with-eg` aliases). OpenCode MCP Tool Mapping is now auto-detected purely from `opencode.json`.

### Changed
- **Claude Code skips `html-report` (`setup.sh`)**: Installs 26 skills in `~/.claude/skills`, prunes an earlier managed copy, and drops the `html-report` dispatch row from `~/.claude/CLAUDE.md`. In a 2-task Opus 5.6 comparison (one run per arm), reports built without the skill matched the source data equally well with `35%` fewer tokens and `38%` less time. Other hosts keep the skill.
- **Catalog count (`28 -> 27` skills)**: Updated `rules/AGENTS.md` §3 (referencing the external `engram-first` skill when `eg` is installed) and §5 (`27 Skills Across 6 Clusters`), related-skill handoffs (`algorithm-optimization`, `code-minimalism`, `codebase-minimalism`, `python-performance`, `code-review`), `README.md`, `COMPARISON.md`, `tests/test_invariants.py`, and `tests/test_setup_script.sh`. Locked `prereg-v1` (`v5.0.0`, `benchmarks/cases/LOCK.json`) remains untouched as a historical `28`-skill baseline.

### Fixed
- **Duplicated rule sections (`setup.sh`)**: Installs no longer keep an old managed section as custom content when only its parenthesized suffix changed (`28 Skills` -> `27 Skills`) or when the section was retired (`## 5. Reporting & Visual Assets`). Custom sections are still preserved.
- **`eg reuse` flag (`rules/AGENTS.md`)**: Replaced the removed `--judge` flag with `--deep`.

## [5.0.1] - 2026-12-21

### Added
- **Call-economy kernel rules (`rules/AGENTS.md`)**: `Call batching`, `Quiet output`, `Contract preservation`, requirement-vs-diff check in `Verify-and-Stop Invariant`, and the provisionally kept scoped direct-read bypass (`hybrid-read-scoped`, `1–2` known short files `<= 800` lines with no caller/reuse lookup needed, preserving Compliance Gate checks when `.engram/index.db` exists). Micro-kernel grows from `13,145` to `13,918` bytes (`13.9 KB`, `96` lines, `< 18 KB` host cap unchanged).
- **Scoped bypass in `engram-first` (`skills/engram-first/SKILL.md`)**: Documented the direct-read bypass matching `rules/AGENTS.md` §3 while keeping Compliance Gate checks mandatory on indexed repositories.
- **`FAILURE_MODES.md`**: Rule, failure mode, and guard table for all call-economy rules (including `Scoped direct-read bypass`) plus measured rejection ledger (`loop-redirect`, hard 2-strike loop-break, unscoped `minimal-hybrid`, `caveman mode`, `term-lag`, `minimal-only`); enforced by `test_call_economy_rules_and_failure_modes`.
- **Agentic cost harness (`benchmarks/precept_bench/agentic/`, `benchmarks/AGENTIC.md`)**: Paired multi-call agent runs on a SHA-256-pinned `notesvc` fixture with `--runner {claude,codex}` (isolated `HOME` and `CODEX_HOME`), `--order interleaved` slot rotation, in-memory single-variable `ablations.py`, mechanism telemetry (`post_last_edit_calls`, `repeated_error_signatures`, `reread_same_file_calls`, `loc_added`, `cost_1h_cache`), G1–G5 gates with `--json`, and `--ablation`/`--agents-md`/`--arms` flags on the single-turn runner (`34` benchmark tests).
- **72-run Codex multi-turn benchmark results (`benchmarks/AGENTIC.md`)**: `hybrid-read-scoped` achieved `PROVISIONAL_KEEP` (`cost_ratio 0.946`, 95% CI `[0.877, 1.024]`, `5/8` tasks cheaper, `24/24` solved, `0` security regressions, `2/2` independent peer review `KEEP`). `term-lag` was rejected (`cost_ratio 1.002`, `2/2` `REJECT`).

### Changed
- **Supported hosts (`setup.sh`, `README.md`, `COMPARISON.md`)**: Kept Antigravity, Claude Code, Codex, OpenCode, Pi, Zed, and ZCode; removed `grok` and temporary `--editors` flag; added `pi` (`~/.pi/agent/AGENTS.md`, portable `~/.agents/skills`).
- **README quick start & benchmark docs (`README.md`, `COMPARISON.md`, `benchmarks/AGENTIC.md`)**: Led with 30-second quick start and demo GIF; synced micro-kernel size to `13.9 KB` (`13,918` B, `-43.7%` from `24.7 KB`) and benchmark test count to `34`.

## [5.0.0] - 2026-12-17

### Added
- **MIT License (`LICENSE`)**: Added MIT License at repository root and enforced its inclusion in offline bundles (`package.sh`).
- **Preregistered Benchmark Harness & Visualizer (`benchmarks/`, `assets/benchmarks/`, `COMPARISON.md`)**: Added the 4-arm placebo-controlled benchmark harness (`prereg-v1`, `LOCK.json`), static Zen Minimalism benchmark SVGs, 10-repo competitive comparison matrix, README overhaul with CI/Release/License badges, and root-anchored `benchmarks/` exclusion in `.gitattributes` / `package.sh`.
- **Benchmark CI Job (`.github/workflows/ci.yml`)**: Added `benchmarks` workflow job running `ruff` and offline `pytest` (`14` tests) via `uv`.

### Changed
- **Skill Catalog Consolidation (44 -> 28 Skills)**:
  - Merged `python-concurrency` and `python-patterns` into `python-pro` (`references/concurrency-and-batch.md`, `references/architecture-and-patterns.md`, `references/parser-generalization.md`), and removed the duplicate `.pre-commit-config.yaml` block from `python-pro`.
  - Merged `code-simplification` into `code-minimalism`.
  - Merged `code-smells` into `codebase-minimalism` (`scripts/smell_scan.py`, `references/fowler-catalog.md`).
  - Merged `verify-and-stop` into `debugging-and-error-recovery` (`references/verification-and-git-gates.md`, `references/subagent-verification.md`, `references/definition-of-done.md`).
  - Merged `context7-mcp` into `tech-research` (`references/context7-docs-lookup.md`).
  - Merged `data-storytelling` into `technical-reporting` (`references/stakeholder-narrative.md`).
  - Merged `rust-async-patterns` and `pyo3-maturin` into `rust-pro` (`references/async-tokio.md`, `references/pyo3-maturin.md`).
  - Consolidated all 8 Dart/Flutter skills into `flutter-pro` with all 8 modules in `references/`.
- **Global Rules Compression (`rules/AGENTS.md`)**: Compressed from 24,695 bytes to 13,145 bytes (13.1 KB, below Antigravity's ~23.9 KB truncation cap) and expanded Section 5 into a 28-skill Kernel Dispatch Map. *Correction (2026-12-24)*: this entry used to say that all safety gates were kept. The compression dropped the ban on deleting user-owned files.
- **Skill Sync & Quality Fixes**:
  - Synced `engram-first` with the live Pillar 0–3 + Stop-and-Answer Budget policy and removed broken relative doc links.
  - Added Adaptive Depth output formatting to `code-review` (`SKILL.md`).
  - Standardized `precommit-initialization` (`source: local`, `id: ruff-check`, `.gitignore` bloat catalog in `references/hygiene-gate-scripts.md`).
  - Added contrastive `Not for ...` boundaries to all 28 skill descriptions.
  - Removed internal template attribution from `skills/precommit-initialization/references/python-stack.yaml`.
- **Installer Defaults (`setup.sh`)**: Enabled `WITH_RUST=true` and `WITH_FLUTTER=true` by default (installing all 28 skills; `--without-rust` and `--without-flutter` remain supported).

## [4.5.3] - 2026-12-16

### Added
- **Strict `.gitignore` & Language-Server Index Hygiene (`rules/AGENTS.md` §4)**: Added portable global directive enforcing proactive `.gitignore` setup before installs/builds/data generation, trailing-slash `O(1)` directory pruning across five stack-matched bloat classes, avoidance of pruning-breaking broad negations, protection of tracked source/lockfiles/`AGENTS.md`/`.agents/`, verification via `git ls-files -ci --exclude-standard` and `git check-ignore`, plus `.git/info/exclude` and LSP `exclude` guidance.
- **Repository Hygiene Audit in `code-review` (`skills/code-review/references/repo-hygiene-audit.md`, `skills/code-review/SKILL.md`, `repo-snapshot-review.md`, `goldfish-code-review-lenses.md`)**: Added read-only `.gitignore` index hygiene and `.pre-commit-config.yaml` setup audit checklists with deterministic probes and reachability-calibrated severities while staying within the 12 KB `SKILL.md` progressive-disclosure budget.
- **Invariant Coverage (`tests/test_invariants.py`)**: Added `test_gitignore_index_hygiene_and_review_invariants()` and updated `code-review` reference count verification from 3 to 4.

### Changed
- **Pre-Commit & Repository Hygiene Alignment (`skills/precommit-initialization/SKILL.md`, `README.md`, `.gitignore`)**: Documented `check-added-large-files` (`--maxkb=5000`) in `precommit-initialization` Universal Baseline paired with `rules/AGENTS.md` §4, updated `README.md` catalog, reference counts, and ownership table, and tightened `precept/.gitignore` for Python caches, logs, backups, and local worktrees.

## [4.5.2] - 2026-12-16

### Added
- **Project Icon (`assets/icon.svg`)**: Added a byte-identical mirror of `assets/brand/icon.svg` at `assets/icon.svg` so OpenCode/Rune project-icon discovery (which only scans `assets/icon.*`, never `assets/brand/`) renders the Precept mark in the sidebar instead of a generic avatar. Documented the discovery order and the 64 KiB/32 px `object-fit: cover` constraints in `assets/brand/README.md`, and added `test_brand_icon_mirror_for_host_discovery` to keep the mirror identical and square.
- **Claude Code Host Support (`setup.sh`, `README.md`, `tests/test_setup_script.sh`)**: Added `claude` to `SUPPORTED_HOSTS`, `detected_claude()` (`~/.claude` or `claude` CLI), `--host claude` filtering, native `~/.claude/skills` sync, `~/.claude/CLAUDE.md` rules installation (preserving custom `##` sections), and Test 14 in `tests/test_setup_script.sh`.

## [4.5.1] - 2026-12-12

### Removed
- **Colab Operator Skill (`skills/colab-operator/`)**: Moved to the private `colab-cli-profile` fork, which is now the single canonical owner of the multi-profile `colab-operator` skill. Removed `--with-colab` / `--without-colab`, the related handoffs in `algorithm-optimization`, `data-science`, and `python-performance`, the README entries, and the skill-specific invariant and setup tests (44 skills, 33 base).

## [4.5.0] - 2026-12-10

### Added
- **Colab Operator Skill (`skills/colab-operator/`)**: Adopted `google-colab-cli` (`v0.8.1`) into Precept as a 2-tier progressive-disclosure skill (`SKILL.md` + `references/colab-cli-playbook.md`) with bidirectional handoffs (`data-science`, `algorithm-optimization`, `python-performance`, `python-pro`, `verify-and-stop`), hybrid `colab run`/`colab new` guardrails, `--auth=adc` 4-scope preflight, explicit `--timeout` + flushed progress rules, plaintext `--env` history security guardrails, and download-before-stop enforcement.
- **Installer Toggle (`setup.sh`)**: Added `--with-colab` (default) and `--without-colab` flags (45 total skills, 34 base skills).
- **Invariant & Setup Tests (`tests/test_invariants.py`, `tests/test_setup_script.sh`)**: Added `test_colab_skill_integrity()`, README reference count entry for `colab-operator`, flag documentation checks, and `--without-colab` / `--with-colab` setup tests.

### Changed
- **Cover Hero Ratio (`assets/brand/cover.svg`)**: Re-laid the hero banner from 1280x720 (16:9) to 1280x480 (8:3) for README use. Monogram height is now phi x wordmark cap height (171.75), the optical gap between the P and `recept` is cap/phi^4 (15.5, was 48), subtitle is 146/phi^3 (34.5px, was 30), and the lockup is centred with equal 103/358 margins. `social-preview.png` is padded to 1280x640 instead of cropped, and `assets/brand/README.md` documents the proportion system.
- **README Header (`README.md`)**: Removed the redundant `# Precept` H1 because the hero banner already carries the wordmark.

## [4.4.1] - 2026-12-10

### Added
- **Brand Assets (`assets/brand/`)**: Added canonical `cover.svg` (1280x720 hero banner) and `icon.svg` (512x512 P monogram), plus PNG derivatives (`icon-512.png`, `icon-32.png`, `social-preview.png` at 1280x640) for surfaces that reject SVG. `README.md` renders the cover as its hero banner and documents the asset directory in the repository tree.
- **Completion Contract (`rules/AGENTS.md` §3, `verify-and-stop`)**: Added `Completion Contract (Plans, Handoffs, Phases)` after `Verify-and-Stop Invariant` so approved multi-phase plans continue cleanly across phases without mid-plan pauses or re-confirmation prompts.
- **Backup Expiry & Cleanup (`rules/AGENTS.md` §4, `scripts/clean-backups.sh`)**: Added portable 24-hour standing-consent backup expiry rules and `scripts/clean-backups.sh` (dry-run default, `--yes` to delete, `--days N`, skips git-tracked files and protected trees).
- **OpenCode MCP Auto-Mapping (`setup.sh`)**: `write_opencode_rules()` now inspects `opencode.json` for `mcp.engram` and `--compact` to append a managed `## OpenCode MCP Tool Mapping` block when `--with-engram` is enabled, while stripping legacy `## 0. engram Code Index - MANDATORY FIRST STEP` sections.
- **Invariant & Setup Tests (`tests/test_invariants.py`, `tests/test_setup_script.sh`)**: Added `test_completion_contract_backup_and_navigation_invariants()` and setup/cleanup integration tests for OpenCode MCP mapping and `scripts/clean-backups.sh`.

### Changed
- **Code Navigation & CLI Tool Preferences (`rules/AGENTS.md` §3, `scripts/install-tools.sh`)**: Expanded `Code Navigation Invariant` with `Index Precondition`, `Lifecycle` (`mem_query`/`mem_touch`/`search`/`reuse --judge`/`impact --diff --co-change`/`mem_write`), `exit 2` qualified-name retry, and `Compliance Gate`. Added `bat` and `delta` (`git-delta`) to `CLI Tool Preferences` and `scripts/install-tools.sh`.
- **Code Review Hygiene (`skills/code-review`)**: Added `Stale Backups` check to `Omission Checklist` and `repo-snapshot-review.md` `untracked artifacts`.

## [4.4.0] - 2026-12-04

### Added
- **Global CLI Tool Preferences (`rules/AGENTS.md` §3)**: Added `CLI Tool Preferences (Shell Execution)` directive prioritizing host built-in structured tools first, and when running shell commands, preferring `rg`, `fd`, `jq`/`yq`, `sg` (`ast-grep`), and `gh` over legacy POSIX defaults.
- **Opt-In CLI Tool Installer (`scripts/install-tools.sh`, `setup.sh`)**: Added standalone `scripts/install-tools.sh` (`--check`, `--install`, `--soft`, `--with-rust`, `--dry-run`) and opt-in `--check-tools` / `--install-tools` flags in `setup.sh` while preserving offline default sync.
- **Invariant & Setup Tests (`tests/test_invariants.py`, `tests/test_setup_script.sh`)**: Added `test_cli_tool_preferences_rule_and_skills()`, documented new `setup.sh` flags in `test_setup_flags_and_hosts_are_documented()`, and added dry-run tests for `--check-tools`, `--install-tools`, and `scripts/install-tools.sh`.

### Changed
- **Skill Tool Integration**: Integrated `fd`/`sg` fallback into `engram-first`, `tokei`/`sg` into `codebase-minimalism`, `sg` preview into `code-simplification`, `gitleaks`/`shellcheck` into `precommit-initialization` (`SKILL.md` + `references/universal-stack.yaml`), `hyperfine` into `python-performance`, `duckdb` CLI metadata inspection into `polars-duckdb`, and `cargo nextest` into `rust-pro`.

## [4.3.0] - 2026-11-18

### Changed
- **Honored Zen Minimalism Default (`ux-product-shaper`, `design-system`)**: Restored `dossier` and warm Zen organic neutrals (`#F7F4EE`, `#22201E`, terracotta/clay accent, Fraunces/Inter typography) as the honored default across UI design skills when domain or aesthetic requirements are open. Removed the anti-pattern penalizing silent warm-beige defaults, and softened Gate 1 from a mandatory multi-axis grill into an alignment pass that prompts only upon explicit user request.
- **Composition Grammar & Job Bands (`design-system`, `html-report`)**: Opened Zen Minimalism presets (`dossier`, `zen-garden`, `chronicle`, `sumi-ink`) across all 7 job bands including `ops-monitor`, `quant-surface`, `developer-console`, and `native-consumer`. Replaced rigid deterministic `SHA-256(task-slug)` hashing with semantic context matching.
- **Visual Expressiveness & Typographic Hierarchy (`design-system`, `html-report`, `ux-critic`)**: Relaxed the rigid 70% non-creative rule to permit font weight `700` on display/hero headings (`--font-display`), soft box shadows, and controlled secondary accents for badges and depth. Updated `ux-critic` to make `THE ONE DELETION` selective rather than mandatory, preserving intentional brand identity and visual flair while upholding WCAG 2.2 AA accessibility.
- **Invariant Verifiers & CI Suites (`tests/test_invariants.py`, `check_html_report.py`)**: Added `test_zen_defaults_and_expressiveness()` verifying `dossier` legality across all job bands and expressiveness markers, updated HTML report validation for display weight 700 and secondary tag accents.

### Added
- **Brand Assets (`assets/brand/`)**: Added canonical `cover.svg` (1280x720 hero banner) and `icon.svg` (512x512 P monogram), plus PNG derivatives (`icon-512.png`, `icon-32.png`, `social-preview.png` at 1280x640) for surfaces that reject SVG. `README.md` renders the cover as its hero banner and documents the asset directory in the repository tree.

## [4.3.0] - 2026-11-18

### Changed
- **Honored Zen Minimalism Default (`ux-product-shaper`, `design-system`)**: Restored `dossier` and warm Zen organic neutrals (`#F7F4EE`, `#22201E`, terracotta/clay accent, Fraunces/Inter typography) as the honored default across UI design skills when domain or aesthetic requirements are open. Removed the anti-pattern penalizing silent warm-beige defaults, and softened Gate 1 from a mandatory multi-axis grill into an alignment pass that prompts only upon explicit user request.
- **Composition Grammar & Job Bands (`design-system`, `html-report`)**: Opened Zen Minimalism presets (`dossier`, `zen-garden`, `chronicle`, `sumi-ink`) across all 7 job bands including `ops-monitor`, `quant-surface`, `developer-console`, and `native-consumer`. Replaced rigid deterministic `SHA-256(task-slug)` hashing with semantic context matching.
- **Visual Expressiveness & Typographic Hierarchy (`design-system`, `html-report`, `ux-critic`)**: Relaxed the rigid 70% non-creative rule to permit font weight `700` on display/hero headings (`--font-display`), soft box shadows, and controlled secondary accents for badges and depth. Updated `ux-critic` to make `THE ONE DELETION` selective rather than mandatory, preserving intentional brand identity and visual flair while upholding WCAG 2.2 AA accessibility.
- **Invariant Verifiers & CI Suites (`tests/test_invariants.py`, `check_html_report.py`)**: Added `test_zen_defaults_and_expressiveness()` verifying `dossier` legality across all job bands and expressiveness markers, updated HTML report validation for display weight 700 and secondary tag accents.

## [4.2.1] - 2026-11-13

### Added
- **Global Rule (`rules/AGENTS.md` §4)**: Added `Execution Reuse & Artifact Caching Gate (Pre-Run Check)` requiring agents to reuse valid prior outputs/checkpoints when inputs and logic are unchanged, and persist reusable intermediate/final results to disk.

### Changed
- **Global Rule (`rules/AGENTS.md` §4)**: Updated `Subprocess & Memory Safety` and `Progress Visibility for Long Tasks` to enforce continuous host RAM / OOM monitoring (terminate immediately for parameter tuning at `>= 85%` RAM or rapid swap growth), 1-minute in-script flushed telemetry, and 5-minute agent status reports with current results, `%` completed, `ETA`, and RAM/OOM status.

## [4.2.0] - 2026-11-11

### Changed
- **Composition grammar (`design-system`)**: Palette, layout, voice, and density are independent axes. A delegated task selects a legal mix from a job band with a stable task-slug hash. HTML reports keep one `data-preset` palette and may set `data-layout` and `data-voice`. Existing reports without those attributes keep the palette's canonical triple.

### Added
- **Spec-Design-Driven UI/UX Discovery Workflow (`ux-product-shaper`)**: Interactive 2-gate Socratic grill across Surface Mode A/B/C, 13 archetypes in 4 style families, layouts `L1`-`L6`, voices `V1`-`V4`, and density scopes. Unranked trade-offs follow `rules/AGENTS.md` §2. Contradiction Halt and four UI/UX Goldfish lenses stay in the product brief path.
- **13-preset design catalog (`design-system`, `html-report`, `ux-critic`, `dashboard-design`, `data-visualization`)**: Zen Minimalism expands from 3 warm-beige presets to 7 (`sumi-ink`, `shoji-grid`, `aizome-indigo`, `yugen-noir` added). Scientific/Plotly (`simple-white`, `plotly-white`, `ggplot2-grammar`), Platform Native (`apple-hig`, `material-you`), and Modern Monochrome (`geist-zinc`) publish token rows. Mode C, six layouts, and four typographic voices ship with the catalog.

## [4.1.0] - 2026-11-11

### Added
- `skills/debugging-and-error-recovery`: stop-the-line triage (reproduce, localize, reduce, fix the cause, guard).
- Adopted text from the 2026-11-11 agent-skills / Astryx comparison: spec interview stop, Phase 0 map, Prove-It, cite-or-flag, keep-or-revert, comment budget, deprecation compulsory/advisory, Definition of Done reference.
- Short pattern deltas only: security Always/Ask/Never, API Hyrum/One-Version/idempotency, symptom-first alerts. No new skills for those topics.

## [4.0.0] - 2026-11-09

### Changed
- Product name is **Precept** (formerly agent-grimoire / agent-skills). GitHub slug, README, setup banner, and offline archives use `precept`.
- `dist/precept.tar.gz` and `dist/precept.zip` replace `dist/agent-grimoire.tar.gz` and `dist/agent-grimoire.zip`. The archive prefix is `precept/`.
- Companion tool sync: `skills/aw-first` renamed to `skills/engram-first`. Updated routing policy, command references (`eg`), MCP server reference (`engram`), and memory paths (`.engram/`).
- Install manifest is `.precept-managed`. Setup automatically migrates both legacy manifests (`.agent-skills-managed` and `.agent-grimoire-managed`) to `.precept-managed` and removes the old files.
- Installer Flags: `--with-engram` and `--without-engram` in `setup.sh` (with backward-compatible aliases `--with-aw`, `--without-aw`, `--with-eg`, `--without-eg`).
- Global Rule: Updated `Code Navigation Invariant` in `rules/AGENTS.md` §3 to route to `engram-first` and `eg`.

## [3.1.0] - 2026-11-08

### Added
- `skills/dashboard-design` (new): Clean, honest, wordless dashboard UI for web and native with KPI strips, same-elapsed-time comparisons, sparklines, ranked breakdowns, popover date pickers, responsive grids, and screenshot QA (+ 10 references).
- `skills/aw-first` (new): Fast code-intelligence routing policy for code agents with the `aw` code index (`agent-weave` CLI & MCP) for symbol callers, callees, impact closures, shortest call paths, definition surroundings, canonical helper search, duplicate detection, and project memory.
- `skills/precommit-initialization` (new): Initialize, standardize, and maintain multi-stage pre-commit hooks, security leakage prevention, and code hygiene across Python, Rust, and polyglot repositories (+ 4 references).
- Centralized `.pre-commit-config.yaml` at repository root for Git hygiene, Ruff linting/formatting, whitespace verification, and pre-push invariant test suite execution.
- Installer Flags: `--with-aw` and `--without-aw` in `setup.sh` to configure `aw-first` installation for environments without `aw`.
- Global Rule: `Optimization Impossibility Consensus Gate (EGM Dual-Expert Review)` in `rules/AGENTS.md` §1 requiring at least two independent expert Goldfish reviewers under EGM in isolated contexts to independently investigate and reach consensus before declaring an optimization unachievable.
- Global Rule: `Code Navigation Invariant` in `rules/AGENTS.md` §3 routing symbol lookups to `aw-first` with explicit fallback for environments without `aw`.

### Changed
- `codebase-minimalism` also triggers on slim, debloat, reduce LOC, cut excess lines, and review a codebase for duplicate or excess code.
- Integrated `aw-first` into `code-minimalism`, `codebase-minimalism`, `code-review`, `algorithm-optimization`, and `python-performance`.
- Integrated `dashboard-design` into `design-system`, `data-visualization`, and `ux-product-shaper`.
- Integrated `precommit-initialization` into `python-pro`, `rust-pro`, `code-review`, and `verify-and-stop`.
- `setup.sh` / `README.md`: Default portable install is 32 of 43 skills; `--all` covers 43.

## [3.0.1] - 2026-11-06

### Added
- `skills/code-smells` (new): Fowler catalog of 21 smell types and a Python structural scanner. The skill writes a refactor plan for the user to approve. It does not edit the scanned code. Its KPI is smells found and smells in plan.

### Changed
- Smell detection lives in `code-smells`. `code-review` no longer restates complexity or identical-line rules. It records a handoff. An extreme breach is more than double the hard cap in `rules/AGENTS.md` §3 with no written justification.
- `codebase-minimalism` writes an excess-LOC refactor plan and does not edit the scanned code. Its KPI is excess LOC found. It does not report a smell count.
- `code-simplification` edits only after the user approves that plan. Dead-code, webhook, and `getattr` rows stay with `deprecation-migration`.
- `setup.sh` / `README.md`: Default install is 29 of 40 skills; `--all` covers 40.

## [3.0.0] - 2026-11-06

### Changed
- Product name is **Agent Grimoire** (formerly agent-skills). GitHub slug, README, setup banner, and offline archives use `agent-grimoire`.
- `dist/agent-grimoire.tar.gz` and `dist/agent-grimoire.zip` replace `dist/agent-skills.tar.gz` and `dist/agent-skills.zip`. The archive prefix is `agent-grimoire/`.
- Install manifest is `.agent-grimoire-managed`. Prune still reads `.agent-skills-managed` from an existing install, then rewrites the new file and removes the old one.
- Host install path stays `~/.agents/skills`. Skill directory names are unchanged.

### Fixed
- `codebase-minimalism` extractor: SCREAMING_SNAKE tokenization, dead-code call counting, route-decorator matching, TypeScript `type` vs `enum`, Python `Flag`/`IntFlag`, `urllib.parse` false HTTP bypass, keyword-only flag params, one-token DTO equality, and Dart function harvest.

## [2.11.0] - 2026-11-06

### Added
- `skills/codebase-minimalism` (new): Cross-module semantic duplication harvest (shadow flags, reinvented helpers, DTO clones, service bypass) with one stdlib extractor, canonical-symbol blueprint, and handoffs to `code-minimalism`, `deprecation-migration`, `python-testing`, and `verify-and-stop`.

### Changed
- `skills/code-minimalism` and `skills/code-review`: Related-skill handoffs into `codebase-minimalism` for repo-wide semantic harvest vs YAGNI-on-write vs diff review.
- `setup.sh` / `README.md`: Default install is 28 of 39 skills; `--all` covers 39.

## [2.10.0] - 2026-11-05

### Added
- `tests/kg_contract_manifest.txt` (new): Static `kg` CLI contract generated from kg 0.2.1, so the drift gate runs in CI without `KG_BIN`.
- `skills/code-index`: Added `kg resolve --stdin` for batch `found`/`ambiguous`/`missing` triage.

### Changed
- `rules/AGENTS.md`: Consolidated §1 into three rules — **Tone, Style & Formatting (ASD-STE100)**, **Adaptive Brevity & Information Density**, and **Token & Action Discipline**. Brevity now scales to task complexity instead of a flat word cap; payload integrity (negations, code, diffs, commands) and exact-metric quantification are explicit.
- `tests/skill_contract_drift.py`: Gates every `kg` command in all `skills/*/SKILL.md` (inline backticks and fenced blocks) against the static manifest; with `KG_BIN` set, also fails when the binary and manifest disagree.
- `skills/code-index`: Noted that `kg tests` misses function-local imports.
- `tests/test_invariants.py`: Updated token-efficiency assertions to the consolidated rule names.

## [2.10.1] - 2026-11-05

### Changed
- `setup.sh`: Default install now contains 27 skills; `--all` covers 38.

### Removed
- `skills/code-index`: Removed the skill and its contract drift gate; the backing CLI is not publicly released.

## [2.9.0] - 2026-11-02

### Added
- `skills/code-index` (new): Fast local code knowledge index wrapper for the `kg` CLI with 13-subcommand decision table, deterministic drift gate, and related-skills handoffs.
- `skills/spec-driven-design`: Added `Lens 7: Security, Privacy & Threat Modeling` and `Specialist Lens: SOTA & Industry Prior-Art` (with `tech-research` and `context7-mcp` handoffs); added Risk-Based Brainstorm Tiering (Core 4 lenses vs Full 7 lenses); codified the Arbitration Precedence Standard (`Security > Correctness > Budget > YAGNI > Ergonomics`).
- Domain-Triggered Personas: Defined specialist extension contracts for `A11y & UI Inclusivity`, `Chaos & Resilience`, `Supply Chain & License Compliance`, and `Eval Rigor & AI Safety` across all three Goldfish skills.

### Changed
- `skills/code-review`: Fixed routing vacuum for diffs `< 100 LOC` touching async/security/crypto via Specialist Escalation; patched Prompt Card Leak for contextual exception logging (`cr-correctness-invariants`) and type discipline (`cr-mechanism-generalization`); standardized deterministic probe to `git grep -nw '<symbol>' -- .`.
- `skills/doubt-driven-development`: Added Plan Review Scope Tiering (Fast Plan Tier 3 lenses vs Full Architecture Tier 5 lenses); added data migration & schema safety audit vector to Lens 4 (`Implementation Readiness`); scoped macro vs micro codebase reuse between Lens 1 and Lens 5.
- `rules/AGENTS.md`: Adopted Token Efficiency rules: **Answer-First & Payload Verbatim**, **Acceptance Criteria First**, **Scope Discipline** orphan cleanup duty, and **Token Discipline** think-in-code context hygiene.
- `skills/code-minimalism/SKILL.md`: Added equal-size tiebreak, test-left-behind checklist, and reply disclosure line.
- `tests/test_invariants.py`: Added automated invariant coverage for Goldfish persona lifecycle, tiering, security lenses, and token-efficiency clauses (35 passing tests).
- Documentation: Added architectural design plan `docs/designs/2026-11-02_goldfish-persona-system-optimization.md` and Goldfish review report `docs/reports/2026-11-02_goldfish-review_goldfish-persona-system-optimization.md`.

## [2.8.0] - 2026-10-30

### Changed
- `rules/AGENTS.md`: Added the **Rules File Discovery** rule. Read only the repository `AGENTS.md` before the first edit; do not read `CLAUDE.md`, `GEMINI.md`, or other agent rules files.
- `rules/AGENTS.md`: Added the **Single Rules File** rule. Add repository rules only to `AGENTS.md` to avoid fragmentation.
- `rules/AGENTS.md`: Extended Context Economy to pass the repository rules file path to subagents.
- `tests/test_invariants.py`: Added `test_rules_file_discovery_rule_present` to lock both rules.

## [2.7.0] - 2026-10-29

### Changed
- `setup.sh`: Flutter/Dart skills are now opt-in via `--with-flutter`. The default install is 27 of 38 skills, skipping the three Rust skills and the eight Flutter/Dart skills.
- `setup.sh`: Added `--without-flutter` to remove previously installed Flutter/Dart skills while preserving base and Rust skills.
- `setup.sh`: `--all` now enables both optional groups (Rust and Flutter/Dart, 38 of 38).
- `README.md`: Documented the opt-in flags and the 27/30/35/38 skill counts.
- `tests/test_setup_script.sh`: Added default, `--with-flutter`, `--all`, and Flutter-revocation coverage.
- `tests/test_invariants.py`: Documented the new Flutter opt-in flags in the setup contract test.

## [2.6.0] - 2026-10-29

### Changed
- `rules/AGENTS.md`: Added the **Task-Skill Handoff** delegation rule. A subagent must receive the owning task-domain skill name and `SKILL.md` path, or use host auto-loading; never the full skill body.
- `rules/AGENTS.md`: Extended the Peer-Review Gate to confirm the reviewer has the owning review skill or persona card.
- `skills/spec-driven-design`, `skills/code-review`, `skills/doubt-driven-development`: Added a `Skill context:` line to each Goldfish dispatch contract.
- `tests/test_invariants.py`: Added `test_dispatch_contracts_include_skill_context` to lock the handoff contract.

## [2.5.0] - 2026-10-29

### Added
- `skills/dart-modern-idioms` (new): Dart 3.x sealed classes, exhaustive switch expressions, pattern matching, records, class modifiers, Effective Dart, async safety, and strict `analysis_options.yaml` configuration.
- `skills/flutter-architecture-data` (new): Feature-first MVVM architecture, Repository/Service patterns, `Result<T>`/`Command`, immutable models, DI, networking, and local persistence.
- `skills/flutter-codegen-release` (new): `build_runner` code generation, dependency hygiene, crash bootstrap, `--dart-define-from-file` flavors, obfuscation, and CI/CD release gates.
- `skills/flutter-navigation-routing` (new): Declarative `go_router` navigation, deep linking, auth redirect guards, nested shell routes, and predictive back gestures.
- `skills/flutter-performance-optimization` (new): 60/120fps frame budgets, widget rebuild minimization, `saveLayer`/`Opacity` avoidance, lazy lists, image caching, and background Isolates.
- `skills/flutter-state-management` (new): Riverpod 3.x Notifier/AsyncNotifier, Bloc/Cubit, and native `ChangeNotifier`/`ValueNotifier` state patterns with async safety.
- `skills/flutter-testing-verification` (new): Deterministic unit/widget/golden/accessibility/integration tests, Fakes over Mocks, `pumpApp` harness, and multi-viewport verification.
- `skills/flutter-ui-responsive-a11y` (new): Adaptive responsive UI, Material 3 theming, `Semantics`, RTL/ARB localization, and RenderFlex overflow fixes.
- `skills/code-review`: Added `dart-modern-idioms` and `flutter-testing-verification` handoffs for Dart/Flutter diff review.
- `skills/ui-accessibility`: Added `flutter-ui-responsive-a11y` handoff for Flutter Semantics and accessibility implementation.
- `skills/design-system`: Added `flutter-ui-responsive-a11y` handoff for Material 3 token implementation.
- `skills/deprecation-migration`: Added `dart-modern-idioms` handoff for Dart 2 to Dart 3 migration.
- `README.md`: Added 8 Flutter/Dart skills to the structure tree, catalog, ownership map, and relationship table; updated counts to 35 of 38.
- `tests/`: Updated installer and reference-count assertions for 38 skills.

## [2.4.0] - 2026-10-29

### Changed
- `skills/html-report`: Replaced the advisory review gate with a blocking delivery gate. Profile classification is deterministic, uncertain reports default to Shared, and delivery is blocked when any gate is unrun, `Not tested`, or `Fail`.
- `skills/html-report`: Added a blocking Visual Quality Bar with a desktop/mobile/reflow/print render matrix, a zero-tolerance hard-fail list, measured contrast and layout checks, and a bounded 2-cycle fix loop.
- `skills/html-report/references/html-report-scaffold.md`: Added table header scopes, extended the structural self-check, added render-evidence commands, and added the ISO-dated review record template.
- `skills/html-report/scripts/check_html_report.py`: Added a stdlib structural validator for the document skeleton, one preset with no switcher, theme and print CSS, focus visibility, table headers, inline handlers, network calls, allowed font and asset policy, duplicate IDs, placeholders, and chart interaction markers.
- `skills/ui-accessibility` and `skills/ux-critic`: Declared their report audits as blocking gates for shared/print and executive HTML reports.
- `tests/test_invariants.py`: Extended `test_html_report_skill_integrity` to lock the blocking gate, render matrix, review record, type floors, and cross-skill blocking handoffs; added `test_html_report_validator_blocks_structural_drift`.
- `README.md`: Updated the `html-report` structure, catalog, and HTML Output pipeline entries to describe the blocking structural and visual gates.

### Added
- `rules/AGENTS.md`: Added mandatory **Progress Visibility for Long Tasks** under §4 Safety & Workspace Hygiene. Requires scripts running >5 seconds or >100 iterations to output progress indicators (`tqdm` or structured interval logging with rate and completion estimates).
- `skills/python-pro`: Documented progress visibility and throttling standards for batch iterations and CLI scripts.
- `tests/test_invariants.py`: Added invariant test `test_progress_visibility_rule_invariants` asserting the presence of progress visibility clauses in `rules/AGENTS.md` and `skills/python-pro/SKILL.md`.
- `skills/spec-driven-design` (new): Two-gate spec workflow with multi-turn clarification, six parallel Goldfish brainstorm lenses, `FeatureRange`/`DetailedRange` drafting, and the Zero-Decision Rule.
- `skills/spec-driven-design/references/spec-templates-and-standards.md`: Six brainstorm lens prompt cards, host dispatch tiers, Heilmeier and feature-spec standards, implementation-readiness rules, CUJ format, and the ISO-dated spec template.
- `skills/codebase-contracts` (new): Peanuts/Hay directory README bootstrap with bounded read-only scouts, plus top-down spec and README drift audit.
- `skills/codebase-contracts/references/peanuts-and-hay-templates.md`: Contract templates, link rules, Re-Implementation Zero-Assumption standard, worker JSON schema, and six-vector drift report format.
- `skills/doubt-driven-development/references/goldfish-review-lenses.md`: Five self-contained review lens cards (Zoom-Out, Comprehension, Design Critic, Implementation Readiness, Codebase Details) with dispatch and reconciliation rules.
- `rules/AGENTS.md`: Added the **Checkable Contest Invariant** under §1 and **Architecture Ownership** plus **Contradiction Halt** under §2.
- `tests/test_invariants.py`: Added a 25-skill graph gate (`in_degree >= 2`, `out_degree >= 2`), README catalog coverage, ISO-dated artifact path checks, and a zero Claude/plugin escape-hatch assertion.
- `skills/code-review/references/goldfish-code-review-lenses.md`: Five orthogonal read-only code review personas (`cr-correctness-invariants`, `cr-mechanism-generalization`, `cr-codebase-reuse-and-contracts`, `cr-concurrency-memory-perf`, `cr-security-trust-boundary`) with risk routing, deterministic `git grep`/AST probes, and the checkable reconciliation template.
- `tests/test_invariants.py`: Added `test_code_review_goldfish_lenses_integrity` to lock the five persona IDs, required probe terms, and zero-emoji rule.
- `skills/html-report` (new): Single-file, self-contained HTML report skill with dual-theme tokens, print/PDF rules, client-side filtering, and a controlled Chart.js CDN exception.
- `skills/html-report/references/html-report-scaffold.md`: HTML skeleton, light/dark/manual CSS tokens, print styles, JS interaction patterns, and the offline self-check.
- `tests/test_invariants.py`: Added `test_html_report_skill_integrity` and extended ISO-date path checks to `html-report`.
- `skills/ux-product-shaper` (new): Surface Mode, information architecture, user flows, and the 8-state product brief.
- `skills/ux-product-shaper/references/product-and-state-contracts.md`: Surface Mode table, IA rules, 8-state matrix, and the `PRODUCT.md` template.
- `skills/design-system` (new): Three-tier W3C DTCG tokens, light/dark parity, component specs, responsive layout, and implementation handoff.
- `skills/design-system/references/token-and-component-specs.md`: Token tiers, naming, type/spacing/motion scales, component spec template, and handoff checklist.
- `skills/ui-accessibility` (new): WCAG 2.2 AA audit procedure, keyboard/focus model, ARIA failure patterns, and the audit report template.
- `skills/ui-accessibility/references/wcag-2-2-audit.md`: Checklist, optional Playwright/axe-core commands, severity, and gate rules.
- `skills/ux-critic` (new): Six-dimension heuristic critique, squint test, Nielsen's ten heuristics, and steering vocabulary.
- `skills/ux-critic/references/heuristic-critique.md`: Critique dimensions, severity, steering commands, and the report template.
- `tests/test_invariants.py`: Added `test_ui_ux_family_integrity` and extended ISO-date checks to the UI/UX family.

### Changed
- `skills/doubt-driven-development`: Upgraded from a single-artifact prompt to the five-lens Goldfish review with semantic split, isolated dispatch, consolidated report, and `PROPOSE FIX` / `CONTEST` / `ESCALATE` / `DECLINE` reconciliation.
- `skills/code-minimalism`: Added Anti-Weeds (Altitude Control) and an explicit Root Cause versus Local Band-Aid rule.
- `skills/tech-research`: Added the handoff boundary to `spec-driven-design` and `technical-reporting`.
- `skills/technical-reporting`: Added spec, drift-report, and decision-lock handoffs; related skills raised to six.
- `skills/code-review`: Added the `codebase-contracts` drift check for documented behavior, explicit async-Rust review handoff, risk-based Goldfish dispatch, and the multi-agent reconciliation verdict.
- `skills/technical-reporting`, `data-visualization`, `plotly-dash`, `data-storytelling`, `algorithm-optimization`, and `code-review`: Added `html-report` handoffs and resolved the Markdown/HTML, static/server, and chart/report boundaries.
- `rules/AGENTS.md` and `README.md`: Documented single-file HTML report ownership and routing.
- All 26 skills: Completed the bidirectional `## Related Skills` graph with at least two inbound and two outbound handoffs per skill.
- `README.md`: Added both new skills to the structure tree and catalog, extended the ownership map and relationship table, added the six-invariant spec gate, and raised the `code-review` reference count to three.
- `tests/test_skills_schema.py`: Removed the hardcoded skill count; the README catalog now defines the expected skill set.
- `setup.sh` and `README.md`: Made the 27-of-30 default explicit; the three Rust skills remain opt-in.
- `rules/AGENTS.md` and `README.md`: Added UI/UX ownership, relationship rows, flowchart nodes, and quick-router entries.
- `skills/spec-driven-design`, `html-report`, `plotly-dash`, `deprecation-migration`, `data-visualization`, `code-review`, and `doubt-driven-development`: Added reciprocal UI/UX handoffs.
- `skills/html-report`: Added a risk-based review gate; shared or print reports require `ui-accessibility`, and executive reports require `ux-critic` before `verify-and-stop`.
- `skills/ui-accessibility` and `skills/ux-critic`: Added reciprocal HTML report handoffs and explicit triggers for report review.
- `tests/test_invariants.py`: Extended `test_html_report_skill_integrity` to assert both report-review handoffs and the three review profiles.
- `skills/ux-product-shaper`, `design-system`, `ui-accessibility`, and `ux-critic`: Added Minimalism Art Style and YAGNI doctrine: Monochrome + 1 Accent, typography caps, token/prop diet, Rule of Three, subtraction pass, THE ONE DELETION, and the Lazy, Not Negligent boundary.
- `skills/html-report`: Consumes the minimalism/YAGNI doctrine from `design-system` and forbids unrequested navigation, search, filter, export, or account chrome.
- `rules/AGENTS.md` and `README.md`: Documented the UI minimalism/YAGNI ownership, catalog wording, and quick-router entries.
- `tests/test_invariants.py`: Extended the UI/UX family integrity test with minimalism/YAGNI markers.
- `tests/test_setup_script.sh`: Default install now asserts `ux-product-shaper` and `design-system`.
- `.github/workflows/ci.yml`: Added a CI workflow for pytest and the setup script tests.
- `.gitignore`: Ignored `.zcode/` session state.
- `skills/data-storytelling`, `data-visualization`, `design-system`, `html-report`, `technical-reporting`, `ux-critic`, and `ux-product-shaper`: Applied the Zen Minimalism upgrade (Kanso, Ma, Shibumi) with warm organic palettes, a unified 2-3 sentence paragraph budget, and three curated HTML report presets (`dossier`, `zen-garden`, `chronicle`).
- `skills/html-report/references/html-report-scaffold.md`: Rebuilt the scaffold around one selected preset, dual-theme tokens, a single top-right Theme toggle, table filtering, print rules, and an offline self-check.
- `skills/html-report`: Adopted a single-preset output contract and a minimal header (title, one provenance line, one top-right Theme toggle); removed the preset switcher, expand/collapse, copy-summary, eyebrow, and status pill.
- `skills/html-report` and `skills/design-system`: Reconciled the typography contract: 2 primary families plus 1 monospace data face, 5 product or 9 editorial sizes, role-based weights, `60ch-70ch` measure, and minimum body/label/code sizes.
- `skills/html-report`: The Google Fonts stylesheet is the only permitted network request; the report must render offline with local fallbacks.
- `skills/data-visualization` and `skills/html-report`: Zen Garden charts now use Dossier's warm data palette while moss remains the UI-only accent.
- `skills/html-report`: Added the native SVG chart interaction contract: hover/focus tooltip, legend dimming, chart-to-table cross-highlight, and always-visible data labels with two-decimal percentages and abbreviated counts.
- `skills/data-visualization`, `ui-accessibility`, and `ux-critic`: Added direct-label formatting, chart keyboard/ARIA checks, and chart-interaction critique rules.
- `tests/test_invariants.py`: Added chart-interaction contract guards.
- `skills/ux-product-shaper/references/product-and-state-contracts.md`: Canonicalized Mode A/Mode B names and added the wording budget.
- `skills/ux-critic/references/heuristic-critique.md`: Documented all six critique dimensions, including YAGNI and signifier honesty.
- `skills/design-system/references/token-and-component-specs.md`: Replaced the cool slate primitive example with a warm stone ramp and declared `--bg-subtle`.

### Fixed
- `skills/html-report`: Restored project-token precedence, the `design-system` YAGNI item, the publish-confirmation rule, the decisive `verify-and-stop` check, and the accessibility/critique checklist gates.
- `skills/html-report`: Aligned preset dimensions with the scaffold (`960px`, `1020px`, `5.25rem`, `1220px`) and replaced the unresolved Chart.js SRI placeholder with a verified SHA-384.
- `skills/data-visualization` and `skills/html-report`: Raised the muted context series to at least 3:1 contrast on every preset surface (`#878079` light, `#746B62` dark).
- `skills/ux-product-shaper`: Resolved the 4-6 versus 4 navigation-cap contradiction by standardizing on 4 items.
- `skills/ux-critic`: Corrected the five-versus-six dimension count and added YAGNI to the report template.
- `skills/technical-reporting` and `skills/data-storytelling`: Unified paragraph budgets and restored the simple-delta and audience principles.
- `tests/test_invariants.py`: Added guards against preset-dimension drift, unresolved SRI placeholders, navigation-cap drift, and prose-budget drift.
- `tests/test_invariants.py`: Added typography-contract, minimal-header, and Zen Garden palette guards.

### Removed
- Hermes host support: deleted `rules/hermes-preamble.md`, `bots/seven-bots/`, and `tests/verify-profiles.sh`; removed Hermes detection, SOUL composition, host routing, and summary output from `setup.sh`.
- Hermes references from the spec, plan, and code-review dispatch contracts; those skills now use native parallel subagents or a sequential cold read.
- Hermes entries from `README.md` and the active test suite. Historical release notes remain unchanged.
- `rules/AGENTS.md`: Removed the response-language protocol. Responses now follow the user's language.

### Fixed
- `setup.sh`: `--host codex|grok|opencode|zed` now installs the portable `~/.agents/skills` root; empty or unknown host values are rejected; clean installs no longer prune native copies.
- `setup.sh`: Rules and config writes are atomic and backed up; custom `##` sections survive; OpenCode JSON errors fail loudly; skill roots use a managed manifest and realpath containment; dead helpers removed.
- `package.sh`: Build from `git archive HEAD` into a staging directory; exclude `.zcode`, `docs`, `.env`, and caches; reject unknown or conflicting flags; preserve previous archives on failure.
- `skills/html-report/scripts/check_html_report.py`: Exact-origin font/Chart.js allowlist; any `on*` handler; URL scheme and `srcset`/`base`/refresh checks; regex network APIs; size check before read; comment-stripped CSS/preset parsing; chosen-preset token validation; secret patterns; CSP validation.
- `skills/html-report`: Added a restrictive CSP to the scaffold, aligned the four-profile ladder, qualified the Chart.js network exception, retained linked review screenshots, and added regression tests for gate bypasses.
- `skills/data-science/scripts/eda_profile.py`: Report sample caps as `unknown (sample-capped)`, sanitize Markdown/HTML in filenames and columns, reject non-positive `--max-rows`, import `Any`, and document `<skill-dir>` invocation.
- `rules/AGENTS.md`: Canonical diff/spec review bounds, hard/soft function-length thresholds, and artifact-path slug/containment rule; report skills now point to the kernel instead of duplicating numbers.
- `skills/deprecation-migration`: Replaced the fixed `/tmp/clone_probe` plus `rm -rf` snippet with `mktemp`, trap cleanup, and validated relative targets.
- `README.md`: Corrected host/project paths, flag semantics, packaging contents, and reference counts.
- `.github/workflows/ci.yml`: Added `ruff`, package-script, and shell-syntax checks.
- `tests/`: Added package-script, EDA profiler, HTML gate bypass/CSP/secret, and contract-drift regressions.

## [2.2.0] - 2026-10-25

### Added
- `rules/AGENTS.md`: Added mandatory **Subprocess & Memory Safety** rules under §4 Safety & Workspace Hygiene. Guards against out-of-memory (OOM) and machine freeze conditions via fail-fast small sampling (100–1,000 rows), line-by-line streaming/chunking, conservative concurrency bounds (`workers <= 4`), and strict execution timeouts.
- `setup.sh`: Added native ZCode Desktop support (`--host zcode`, `~/.zcode/AGENTS.md`, `~/.zcode/skills`).
- `tests/test_invariants.py`: Added automated AST complexity budget checks (`depth <= 3`) for all skill scripts, forbidden emoji/HTML tag detection across skills, and recursive internal reference validation.

### Changed & Hardened
- `skills/data-science/scripts/eda_profile.py`: Hardened bounded reading (stops scanning immediately once `--max-rows` is reached), flattened AST indentation nesting to `<= 2`, handled ragged CSV extra columns without crashing, and escaped pipe/newline characters in Markdown summary tables.
- `skills/verify-and-stop`: Replaced emoji bullets with standard Markdown formatting to enforce `rules/AGENTS.md` §1 (`Zero emojis`).
- `skills/code-minimalism`: Refactored to reference `rules/AGENTS.md` §2 directly and added concrete Anti-Bloat Heuristics table, eliminating micro-kernel rule restatement.
- `skills/code-review`: Fixed corrupted HTML tag and renumbered duplicate section numbers in `references/repo-snapshot-review.md`.
- `package.sh` & `.gitignore`: Cleaned stale zip archives before building, excluded `.ruff_cache/`, `.tmp/`, and `.scratch/` from distribution bundles, and added missing patterns to `.gitignore`.
- `setup.sh`: Extended OpenCode detection to check `~/.config/opencode` (XDG standard) and passed config paths to Python via `sys.argv` instead of inline string interpolation.

### Removed
- `setup.sh` & `README.md`: Safely deprecated and pruned discontinued coding agent host configurations and installation logic: Cursor, Windsurf, Claude Code, Pi Agent, DeepSeek Harness, and Eigent Desktop.

## [2.1.0] - 2026-10-24

### Added
- `setup.sh`: Native Zed Editor integration (`--host zed`) installing global rules to `~/.config/zed/AGENTS.md` and discovering portable skills in `~/.agents/skills`; safely preserves existing user commit message rules.
- `bots`: Added bounded role templates and shared bot contract for agentic teams.
- `algorithm-optimization`: Extracted `references/query-suggestion-experiments.md` for pre-submission autocomplete experiments, synthetic prefix cohorts, and independent scorer parity gates.
- `verify-and-stop`: Added `references/subagent-verification.md` for independent parent-agent verification of delegated multi-stage workflows.
- `tests/test_setup_script.sh`: Added automated host detection and dry-run target validation for Zed Editor.

### Optimized
- `code-review`: Extracted declarative skill-bundle review and scan scope verification into `references/repo-snapshot-review.md`.
- `skills`: Enforced Progressive Disclosure budget constraints (`<= 250` lines and `<= 12 KB`) across all skills including `algorithm-optimization`, `code-review`, and `verify-and-stop`.

## [2.0.0] - 2026-10-23

### Added
- `polars-duckdb`: Dedicated tabular data engineering skill with dataset-size engine routing (`<100 MB` Pandas 2.x PyArrow/CoW vs `100 MB–100 GB` Polars lazy API & DuckDB SQL), mandatory join-grain validation (`validate="m:1"`), and `references/pandas-to-polars-migration.md`.
- `data-science`: Deterministic CLI profiler `scripts/eda_profile.py` for CSV, TSV, JSONL, and Parquet files and `references/ab-testing-and-causal.md` covering Sample Ratio Mismatch (SRM) chi-square gates, CUPED variance reduction, and quasi-experimental causal inference.
- `code-minimalism`: Extracted `references/generalization-and-export-audits.md` for dialect-copy and vocabulary export consolidation audits.
- `deprecation-migration`: Extracted `references/dead-code-and-untracking-audits.md` for runtime dead-code probes and `git archive HEAD` untracking verification.
- `package.sh`: Added `.zip` distribution archive generation (`dist/skills.zip` and `dist/agent-skills.zip`) alongside `.tar.gz` bundles.

### Optimized
- `data-science`: Upgraded with leakage-free `Pipeline`/`ColumnTransformer` rules, structure-matched cross-validation (`StratifiedKFold`, `GroupKFold`, `TimeSeriesSplit`), baselines-first modeling ladder, probability calibration, and slice evaluation; removed duplicated search-ranking replay prose.
- `data-visualization`: Added Form-Before-Library gate, Okabe-Ito colorblind-safe categorical palette defaults, semantic color rules (categorical, sequential, diverging, highlight), and cross-chart color consistency invariants.
- `algorithm-optimization`, `code-minimalism`, `deprecation-migration`, `python-pro`, `python-concurrency`: Enforced strict Progressive Disclosure (`<= 250` lines and `<= 12 KB` per `SKILL.md`), purging session-specific literals while preserving domain playbooks in `references/`.
- `python-performance` & `python-testing`: Standardized `resources/implementation-playbook.md` into `references/implementation-playbook.md` across all skills.
- `tests/test_invariants.py` & `tests/test_skills_schema.py`: Fixed hardcoded skill-tuple blind spot in `test_cross_skill_references_exist`, added file-existence verification for all `references/` and `scripts/` paths, and enforced Progressive Disclosure line/byte caps for the 23-skill catalog.

## [1.5.0] - 2026-10-16

### Optimized
- `rules/AGENTS.md`: Mandatory targeted test execution (`pytest <file> -k <test>`, `cargo test <test>`), prohibiting full-suite repetition during incremental edits.
- `rules/AGENTS.md` & `code-review`: Verification deduplication invariant reusing prior passing test/lint outputs instead of re-running identical suites.
- `code-review`: Scoped pre-flight quality gate to changed files (`pre-commit run --files <changed_files>`) and targeted tests; skipped completely for non-executable diffs.
- `python-pro`: Gated full pre-commit execution (`--all-files`) strictly to one-time repository bootstrapping; switched Makefile `pre-commit-run` to target git diff modified files.
- `verify-and-stop`: Enabled immediate proof reuse from preceding step, preventing redundant post-review test executions.
- `python-testing` & `code-simplification`: Confined flaky-test (`PYTHONHASHSEED=random`) and refactoring test passes strictly to modified modules.
- `rules/AGENTS.md` & `python-testing`: Prioritized 4 parallel workers (`pytest -n 4` via `pytest-xdist`) across global rules and Python skills to accelerate test runs.

### Added
- `setup.sh`: Hermes host writes `~/.hermes/SOUL.md` from `rules/hermes-preamble.md` plus `rules/AGENTS.md`. It does not copy skills into `~/.hermes/skills`.
- `setup.sh`: DeepSeek Harness host integration installing global rules (`$DSH_HOME/AGENTS.md`, default `~/.dsh/AGENTS.md`) and native skills (`~/.dsh/skills`); detects `$DSH_HOME`, the macOS app bundle, or a `dsh` CLI on `PATH`.
- `setup.sh`: OpenAI Codex Desktop and CLI host integration installing global rules (`~/.codex/AGENTS.md`) and discovering skills (`~/.agents/skills` / `~/.codex/skills`).
- `code-review`: Automated quality pre-flight gate running targeted `pre-commit` and tests before semantic review.
- `code-review`: Reviewability budget (diff <= 400 LOC) and blast radius public surface gates.
- `code-review`: Omission checklist (resource cleanup in error paths, observability/logging, negative/edge tests, docs synchronization).
- `code-review`: Performance & Concurrency review gate guarding shared mutable state across async tasks and worker threads.
- `code-review`: Mandatory drop-in code fix diff and failure scenario for all Critical and Important findings.
- `python-testing`: Property-based testing with `hypothesis` for invariant and parser verification.
- `python-testing`: Determinism and flaky-test guards (`PYTHONHASHSEED=random`, `time-machine` for time freezing).
- `python-testing`: Strict pytest configuration (`addopts = "--strict-markers --strict-config -ra"`).
- `python-pro`: PEP 561 `py.typed` packaging invariant for typed Python libraries.
- `python-pro`: PEP 695 native type aliases (`type`) and generic functions (`def fn[T]()`).
- `python-pro`: Boundary distinction between Pydantic v2 (external I/O) and `@dataclass(slots=True)` (internal hot loops).
- `python-concurrency`: Modern `asyncio.TaskGroup` structured concurrency with `except*` composite exception handling (PEP 654).
- `python-concurrency`: Cancellation hygiene prohibiting swallowing `asyncio.CancelledError`, and `asyncio.shield()` for critical cleanup.
- `python-patterns`: Standard `src/` layout recommendation for production Python libraries.
- `python-patterns`: Three-Tier Model separation (Domain `dataclass(slots=True)` vs API Pydantic vs Persistence Entity).
- `python-patterns`: Boundary configuration pattern using `pydantic-settings`.
- `python-performance`: SOTA memory profiler `memray` (Bloomberg) tracking native C and Python heap allocations.
- `python-performance`: Drop-in SIMD and C-extension accelerator catalog (`orjson`, `stringzilla`, `rapidfuzz`, `polars`).
- `python-performance`: Zero-copy buffer slicing via `memoryview`.
- `pyo3-maturin`: PyO3 0.21+ `Bound<'py, T>` smart pointer idioms enforcing compile-time GIL lifetime checks.
- `pyo3-maturin`: Zero-copy memory buffer exchange via Python buffer protocol (`PyBuffer`) and `numpy` array slices.
- `pyo3-maturin`: Native Polars expression plugin pattern via `pyo3-polars`.

## [1.4.0] - 2026-10-03

### Added
- `python-pro`: Canonical `.pre-commit-config.yaml` template with Ruff, Pyright, Bandit, Complexipy ratchet, Vulture, and Pip-audit.
- `python-pro` & `code-review`: Automated code clone and duplication detection via `jscpd` (target threshold <= 3%).
- `python-pro`: Standard Makefile targets (`pre-commit-install`, `pre-commit-run`, `duplication-check`).

## [1.3.0] - 2026-10-02

### Added
- `rules/AGENTS.md`: Quantitative structural complexity thresholds (Nesting Depth <= 3, Cyclomatic Complexity <= 10, Cognitive Complexity <= 15, Function Length <= 50 LOC).
- `code-simplification`: Refactoring recipes for complexity (Invert & Guard, Dispatch Table, Pipeline and Decomposition).
- `code-review`: Complexity review gates (Important for CC > 10, Critical for CC > 20).
- `python-pro`: Ruff complexity rules (`C901`, `PLR0912`, `PLR0915`).
- `rust-pro`: Clippy cognitive complexity thresholds.

## [1.2.0] - 2026-09-23

### Added
- `rules/AGENTS.md`: Micro-kernel rule architecture with YAGNI code generation ladder.
- `verify-and-stop`: Disciplined execution and termination protocol preventing runaway loops.
- `setup.sh`: Selective Rust installation (`--with-rust` flag, skipping Rust skills by default).

## [1.1.0] - 2026-09-15

### Added
- `rules/AGENTS.md`: Subagent parallel planning and independent peer-review protocol.
- `rules/AGENTS.md`: Simplified Technical English (ASD-STE100) and token discipline standards.

## [1.0.0] - 2026-09-14

### Added
- Initial portable multi-agent customization suite (`setup.sh`, `package.sh`).
- Portable `~/.agents/skills` architecture shared across Antigravity, Cursor, Pi, and Grok.
- 16 core skills for Python, Rust, data science, visualization, and code review.
