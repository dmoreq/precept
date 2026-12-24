<p align="center">
  <img src="assets/brand/cover.svg" alt="Precept — Portable Rules Kernel &amp; Skill Catalog" width="100%">
</p>

<p align="center">
  <a href="https://github.com/dmoreq/precept/actions/workflows/ci.yml"><img src="https://github.com/dmoreq/precept/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://github.com/dmoreq/precept/releases/latest"><img src="https://img.shields.io/github/v/release/dmoreq/precept?color=D95D39" alt="Release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-1C1C1E" alt="MIT License"></a>
</p>

**Makes your coding agent follow one consistent set of engineering rules and skills, whichever agent you use.**

Precept is a portable rules kernel (`13.8 KB`) and `27`-skill engineering catalog for coding agents. It installs one `AGENTS.md` micro-kernel and graph-linked skills across Antigravity, Claude Code, Codex, OpenCode, Pi, Zed, and ZCode with zero runtime dependencies.

## Try it in 30 seconds

```bash
git clone https://github.com/dmoreq/precept && mkdir my-repo && cd my-repo
../precept/setup.sh --project    # writes ./AGENTS.md (13 KB) + ./.agents/skills (27 skills), nothing else
```

Open the folder in Claude Code, Codex, OpenCode, Pi, Zed, ZCode, or any host that reads `AGENTS.md`, and ask which skills are available.
Run `./setup.sh` without `--project` to install for every detected host on this machine.

<p align="center">
  <img src="assets/demo.gif" alt="setup.sh --project installs AGENTS.md and 28 skills into a repo" width="100%">
</p>

---

## Installation & Setup

Skills install into `~/.agents/skills` (scanned by Codex, OpenCode, Pi, Zed, and ZCode) plus each host's native root. Filtering with `--host codex`, `opencode`, `pi`, or `zed` also populates that portable root.

Claude Code does not get `html-report`: it builds single-file HTML reports without the skill. The installer also removes that row from `~/.claude/CLAUDE.md`. Other hosts keep the skill.

```bash
chmod +x setup.sh
./setup.sh                    # Installs all 27 skills (26 on Claude Code) + rules/AGENTS.md
./setup.sh --without-rust     # 26 of 27: skips rust-pro
./setup.sh --without-flutter  # 26 of 27: skips flutter-pro
./setup.sh --project          # Install into current repo (.agents/skills + AGENTS.md)
```

### Host Discovery Paths

| Host | Rules file | Skill roots scanned (priority order) |
|---|---|---|
| portable | - | `~/.agents/skills` |
| project | `<project>/AGENTS.md` | `<project>/.agents/skills` |
| Codex | `~/.codex/AGENTS.md` | `~/.agents/skills`, `~/.codex/skills` (native mirror only) |
| Antigravity | `~/.gemini/GEMINI.md` | `~/.gemini/config/skills`, `~/.gemini/antigravity-cli/skills` |
| Claude Code | `~/.claude/CLAUDE.md` | `~/.claude/skills` (no `html-report`) |
| Pi | `~/.pi/agent/AGENTS.md` | `~/.agents/skills` |
| Zed | `~/.config/zed/AGENTS.md` | `~/.agents/skills` |
| OpenCode | `~/.config/opencode/AGENTS.md` | `~/.agents/skills`, `<project>/.opencode/skills` |
| ZCode Desktop | `~/.zcode/AGENTS.md` | `~/.zcode/skills`, `~/.agents/skills`, `<repo>/.zcode/skills` |

### Installer Flags & Companion Scripts

```bash
./setup.sh --with-rust              # include Rust skill (default)
./setup.sh --without-rust           # skip Rust skill
./setup.sh --with-flutter           # include Flutter/Dart skill (default)
./setup.sh --without-flutter        # skip Flutter/Dart skill
./setup.sh --all                    # include all 27 skills (same as default)
./setup.sh --dry-run                # print destinations only
./setup.sh --host pi,codex          # subset of hosts; portable root is auto-included
./setup.sh --project                # current repo: .agents/skills + AGENTS.md
./setup.sh --link                   # symlink skills from this clone (dev)
./setup.sh --mirror-native          # also copy into native host skills dirs
./setup.sh --check-tools            # check status of recommended CLI tools (offline)
./setup.sh --install-tools          # install missing recommended CLI tools via Homebrew
./setup.sh --force                  # replace unmanaged same-name skill dirs and create undetected host dirs
```

Check or install recommended CLI tools (`rg`, `fd`, `sg`, `jq`, `yq`, `bat`, `delta`, `gh`, `tokei`, `shellcheck`, `gitleaks`, `duckdb`, `hyperfine`, plus `cargo-nextest` with `--with-rust`) independently:

```bash
./scripts/install-tools.sh --check
./scripts/install-tools.sh --install --with-rust
./scripts/clean-backups.sh          # dry-run expired untracked agent backups (> 24h)
./scripts/clean-backups.sh --yes      # delete expired untracked backups
```

Rules files are written atomically with timestamped `.bak.<timestamp>.<pid>` backups and preserve custom `##` sections. Skill roots track installed names in `.precept-managed` (migrating legacy `.agent-grimoire-managed` and `.agent-skills-managed` manifests). Restart each agent session after install.

---

## Skills Catalog

| Skill Name | Purpose |
| :--- | :--- |
| **`algorithm-optimization`** | Systematic workflow to optimize algorithms/processes against target metrics while guarding healthy cases. |
| **`code-minimalism`** | Forces simplest, shortest code (YAGNI, stdlib first) and simplifies working code without changing behavior. |
| **`code-review`** | Systematic multi-axis review for Python & Rust (correctness, safety, performance, YAGNI, `.gitignore`/pre-commit hygiene). |
| **`codebase-contracts`** | Generate Peanuts/Hay directory README contracts from code, then audit spec and README drift across six vectors. |
| **`codebase-minimalism`** | Harvest symbols, scan Fowler code smells, and write read-only `cut_loc` refactor plans across modules. |
| **`dashboard-design`** | Clean, honest dashboard UI: KPI cards, charts, heatmaps, same-elapsed-time comparisons, filters, and screenshot QA. |
| **`data-science`** | Statistical modeling, machine learning, A/B testing, exploratory analysis, and causal inference. |
| **`data-visualization`** | Plotly-first clean visual creation, SVG export, text density hygiene, and anti-overlap QA. |
| **`debugging-and-error-recovery`** | Stop-the-line triage (reproduce, localize, reduce, fix, guard) and disciplined verify-and-stop completion protocol. |
| **`deprecation-migration`** | Safely sunset, replace, and migrate legacy APIs/systems using Strangler, Adapter, and Feature Flags. |
| **`design-system`** | Build minimalist 3-tier W3C DTCG tokens, 13 curated archetypes, 4 typographic voices, 6 layout geometries, and dual themes. |
| **`doubt-driven-development`** | Adversarial review to stress-test high-risk decisions and uncover unstated assumptions. |
| **`flutter-pro`** | End-to-end Dart 3 & Flutter engineering: sealed classes, Riverpod/BLoC, GoRouter, adaptive UI/a11y, tests, Impeller, CI. |
| **`html-report`** | Single-file, self-contained HTML reports with blocking visual gate, 13 presets, dual-theme tokens, and print/PDF fidelity. |
| **`plotly-dash`** | Production-grade Plotly Dash apps with modular layouts, disciplined callbacks, state hygiene & performance. |
| **`polars-duckdb`** | High-performance tabular data wrangling, ETL, and analytical SQL with Polars, DuckDB, PyArrow, and Pandas 2.x. |
| **`precommit-initialization`** | Initialize and maintain pre-commit/pre-push hooks, `.gitignore` index hygiene, and security gates across stacks. |
| **`python-performance`** | Measure-first, profile-driven optimization with `cProfile`, `py-spy`, `scalene`, and `memray`. |
| **`python-pro`** | Implement/modernize Python modules (`uv`, `ruff`, `pyright`), framework/layout architecture, and `asyncio`/threads/processes. |
| **`python-testing`** | Pytest strategies, focused fixtures, boundary mocking, async/property tests, and golden-set audits. |
| **`rust-pro`** | Production Rust (Edition 2024 / rustc 1.85+), Tokio structured concurrency/channels, and PyO3/Maturin native extensions. |
| **`spec-driven-design`** | Turn a concept into an owner-approved spec with a 4- or 7-lens brainstorm, Gate 1/Gate 2, and Zero-Decision drafting. |
| **`tech-research`** | SOTA methods, benchmark comparison, and version-sensitive library/API doc lookup via Context7 MCP. |
| **`technical-reporting`** | Saved formal markdown (benchmarks, ADRs, Mermaid, asset paths) and validated stakeholder Hook -> Ask narratives. |
| **`ui-accessibility`** | Audit WCAG 2.2 AA, keyboard and focus models, ARIA, contrast, target size, and reduced motion. |
| **`ux-critic`** | Red-team rendered UI with Dieter Rams, heuristic critique, 5-axis design compliance, and intentional subtraction pass. |
| **`ux-product-shaper`** | Spec-design-driven UI/UX discovery: 5-axis design alignment, Surface Mode (A/B/C), layout geometry, and 8-state contract. |

---

## Empirical Effectiveness

| Pillar | Verified Metric | Source |
| :--- | :--- | :--- |
| **Micro-Kernel Size** | `13,850` B (`95` lines, `-43.9%` from `24.7 KB`, `< 18 KB` host cap) | [`rules/AGENTS.md`](rules/AGENTS.md) |
| **Empirical Skill Pack** | `27` skills (`63` references, `4` scripts); `engram-first` migrated to the companion `engram` repo | [`skills/`](skills/) |
| **Automated Invariants** | `78` repository pytest invariants + `56` benchmark tests + shell setup/package suites | [`tests/test_invariants.py`](tests/test_invariants.py) |
| **Preregistered Benchmark** | 4-arm placebo-controlled (`bare`, `agents`, `placebo`, `skill`), `LOCK.json` | [`benchmarks/PREREGISTRATION.md`](benchmarks/PREREGISTRATION.md) |

> **Data Status (`2026-12-17`)**: Metrics and charts below report the **`DEV BASELINE`** (`v4.5.3` judged `dev` runs, `v5.0.0` `dev` regression check, and Phase D judge calibration). The confirmatory `test` split (`756` AB + `215` Routing, `200` sanitized real-world cases, leakage `dev 0.9%` / `test 1.9%`) is **SHA-256 locked** in [`benchmarks/cases/LOCK.json`](benchmarks/cases/LOCK.json) and awaits Phase F execution.

| Evaluation Slice | Status | Verified Result |
| :--- | :--- | :--- |
| **H1 Package Lift (`dev`, Core 10, `n=1,200`)** | `DEV BASELINE` | `bare 74.84% -> agents 75.73% -> placebo 74.59% -> skill 77.95%` (**`+3.4 pp`**, `95% Cluster CI [+0.4, +6.7]`, `p = 0.0031`, PASS) |
| **Non-Core `dev` (`70` paired) & Truncation** | `DEV BASELINE` | `skill - placebo = +9.21 pp`; token-cap truncations dropped `16` (`bare`) -> `3` (`skill`) |
| **H4 Healthy Guard Non-Inferiority (`dev`)** | `DEV BASELINE` | `+2.81 pp` (`1-sided 95% CI low = -1.94 pp > -5.00 pp` margin, PASS) |
| **`v5.0.0` Kernel Compression (`13.1 KB` vs `24.7 KB`)** | `DEV BASELINE` | Eliminated `agents - bare` nano regressions (`82.4% vs 81.0%` `python-pro`, `89.7% vs 88.4%` `code-minimalism`, `95.0% vs 83.3%` `code-review`) |
| **`v5.0.0` Routing Top-1 (`dev`, `28` skills)** | `DEV BASELINE` | `167/224 = 74.6%` (`95% CI [68.5%, 79.8%]`) |
| **Phase D Blinded Judge Calibration (`n=150`)** | `VERIFIED` | **`88.7%` agreement (`133/150`)**, **`Cohen's kappa = 0.7711`** (`>= 0.70` gate PASS) |
| **Locked Confirmatory Test** | `LOCKED / PENDING` | Phase F unblinding pending (`756` AB + `215` Routing); regenerate charts with `precept_bench.visualize --unblind` |

<p align="center">
  <img src="assets/benchmarks/ab_arms_trajectory.svg" alt="4-Arm Accuracy Trajectory and Case-Type Breakdown (DEV BASELINE)" width="100%">
</p>

<p align="center">
  <img src="assets/benchmarks/skill_lift_forest.svg" alt="Per-Skill Lift vs Length-Matched Placebo Forest Plot (DEV BASELINE)" width="100%">
</p>

### Do agents open and use the skills? (`PILOT`, `2026-12-24`)

The charts above put the skill in the prompt. This pilot lets the agent decide, in Codex CLI and in a small read-only agent with GPT-5.4 nano and Claude Sonnet 5.

- **Agents mostly fail by opening no skill, not the wrong one.** Sonnet 5 opened the expected skill in `21/27` prompts. Codex did so in `58/82` runs on prompts for our six weakest skills, with `2` wrong opens.
- **A long rules file can stop a small model from opening skills.** On `28` prompts it had already handled once without our rules, GPT-5.4 nano opened the expected skill in `13` without them and in `2` with them. No single section is the cause, and unrelated text lowers it too. Rules against no rules was not tested on stronger models.
- **Skills did not raise task scores in this pilot, and cost `1.65x` in weighted tokens.** Codex scored `0.94` with and without skills on `7` tasks. The tasks were too easy to show a gain.
- **Clearer descriptions helped on new prompts.** Opening rose from `19/83` to `40/83` with six rewritten descriptions. Four passed the keep rule and ship; two were reverted. The gain did not appear on the older `dev` prompts with nano.
- **The pilot found a real defect.** Codex could not load three skills because of a broken frontmatter fence since `v5.0.0`. This is fixed and tested.

<p align="center">
  <img src="assets/benchmarks/skill_trigger.svg" alt="Share of prompts where agents opened the expected skill, and task score with relative cost by arm (PILOT)" width="100%">
</p>

Methods, limits, and all numbers: [`benchmarks/AGENTIC.md`](benchmarks/AGENTIC.md#skill-evaluation-pilot).

See [`benchmarks/README.md`](benchmarks/README.md) for all four charts (including routing confusion hotspots and Phase D judge calibration) and [`benchmarks/PREREGISTRATION.md`](benchmarks/PREREGISTRATION.md) for statistical hypotheses H1–H4.

---

## How Precept Compares

Snapshot verified via GitHub API on `2026-12-17`. Full 10-repo matrix, technical differentiators, and honest "when to choose another repo" trade-offs live in [`COMPARISON.md`](COMPARISON.md).

| Repository | Stars | Focus | Compressed Kernel (`<18 KB`) | Automated Invariants | Placebo Benchmark | Multi-Host + Air-Gap |
| :--- | ---: | :--- | :---: | :---: | :---: | :---: |
| **Precept** | — | Micro-kernel + `27` graph-linked skills | **Yes (`13.8 KB`)** | **Yes (`78` tests)** | **Yes (`prereg-v1`)** | **Yes (`setup.sh` + `package.sh`)** |
| [`obra/superpowers`](https://github.com/obra/superpowers) | `339,206` | TDD/debug/worktree methodology (`15` skills) | No | Yes | No | Plugin shims |
| [`affaan-m/ECC`](https://github.com/affaan-m/ECC) | `323,951` | Harness optimization (`328` skills, hooks) | No | Yes | No | Node/plugin ecosystem |
| [`anthropics/skills`](https://github.com/anthropics/skills) | `208,735` | Reference `SKILL.md` catalog (`19` skills) | No | No | No | Open `agentskills.io` spec |
| [`github/spec-kit`](https://github.com/github/spec-kit) | `155,908` | Spec-Driven Development CLI toolkit | No | Yes | No | Multi-agent CLI |
| [`bmad-code-org/BMAD-METHOD`](https://github.com/bmad-code-org/BMAD-METHOD) | `56,876` | Agile multi-agent workflow framework | No | Yes | No | Multi-IDE (`npx`) |
| [`vercel-labs/skills`](https://github.com/vercel-labs/skills) | `43,947` | Universal `npx skills` package manager | No | No (`agent-skills`) | No | `npx` (requires Node/net) |
| [`agentsmd/agents.md`](https://github.com/agentsmd/agents.md) | `26,067` | Open `AGENTS.md` format standard | Spec only | N/A | N/A | Standard adopted by Precept |

---

## Repository Structure

```text
precept/
├── rules/
│   └── AGENTS.md                    # Global agent behavioral directives & micro-kernel (13.8 KB)
├── skills/
│   ├── algorithm-optimization/        # Systematic KPI & algorithm improvement loop (+ 4 references)
│   ├── code-minimalism/               # YAGNI-first minimalist code & behavior-preserving simplification (+ 1 reference)
│   ├── code-review/                   # Multi-axis review + YAGNI/bloat/hygiene gate (Adaptive Depth) (+ 4 references)
│   ├── codebase-contracts/            # Peanuts/Hay README contracts + spec/code drift audit (+ 1 reference)
│   ├── codebase-minimalism/           # Cross-module excess-LOC & Fowler code-smell refactor plans (+ 3 references, 2 scripts)
│   ├── dashboard-design/              # Clean, honest dashboard UI, KPI strips & monitoring grids (+ 10 references)
│   ├── data-science/                  # EDA, modeling, statistics, causal inference & A/B (+ 1 reference, script)
│   ├── data-visualization/            # Plotly-first charts, layout optimization & anti-overlap QA
│   ├── debugging-and-error-recovery/  # Stop-the-line failure triage & verify-and-stop completion (+ 3 references)
│   ├── deprecation-migration/         # Safe removal, replacement & sunsetting of legacy APIs (+ 2 references)
│   ├── design-system/                 # 3-tier DTCG tokens, component specs & dual themes (+ 2 references)
│   ├── doubt-driven-development/      # Adversarial review of non-trivial architectural choices (+ 1 reference)
│   ├── flutter-pro/                   # Dart 3 & Flutter architecture, state, GoRouter, UI/a11y, tests & CI (+ 8 references)
│   ├── html-report/                   # Single-file HTML reports, visual gate & print-ready PDF (+ 2 references, script)
│   ├── plotly-dash/                   # Interactive Python data apps with Plotly Dash
│   ├── polars-duckdb/                 # High-performance DataFrame & local SQL ETL (+ 1 reference)
│   ├── precommit-initialization/      # Multi-stage git hooks, .gitignore hygiene & security gates (+ 4 references)
│   ├── python-performance/            # Profile-driven runtime, memory & I/O optimization (+ 1 reference)
│   ├── python-pro/                    # Modern Python 3.12+, architecture layout & concurrency (+ 4 references)
│   ├── python-testing/                # Pytest strategies, fixtures, mocks & golden-set audits (+ 2 references)
│   ├── rust-pro/                      # Production Rust 2024+, Tokio async & PyO3/Maturin FFI (+ 2 references)
│   ├── spec-driven-design/            # 7-lens brainstorm + Zero-Decision spec drafting (+ 1 reference)
│   ├── tech-research/                 # SOTA survey, benchmark comparison & Context7 library docs (+ 1 reference)
│   ├── technical-reporting/           # Saved formal Markdown (ADRs, benchmarks) & Hook->Ask briefs (+ 2 references)
│   ├── ui-accessibility/              # WCAG 2.2 audits, keyboard/focus & ARIA (+ 1 reference)
│   ├── ux-critic/                     # Heuristic and visual critique, Zen subtraction & steering (+ 1 reference)
│   └── ux-product-shaper/             # Surface Mode, IA & 8-state product contracts (+ 1 reference)
├── assets/
│   ├── icon.svg                     # Host discovery icon (byte-identical mirror of brand/icon.svg)
│   ├── benchmarks/                  # Static Zen Minimalism SVGs generated by precept_bench.visualize
│   └── brand/                       # Cover banner, P monogram icon, PNG derivatives
├── benchmarks/                      # Preregistered 4-arm Kaggle benchmark harness & visualizer
├── tests/                           # 78 automated schema, graph & invariant verification tests
├── scripts/
│   ├── clean-backups.sh             # Reclaim expired untracked agent backup files (> 24h)
│   └── install-tools.sh             # Opt-in CLI tool status check and Homebrew installer
├── COMPARISON.md                    # 10-repo landscape matrix, differentiators & honest trade-offs
├── CHANGELOG.md                     # Keep a Changelog version history & release notes
├── setup.sh                         # Unified setup (installs all 27 skills by default; see --help)
├── package.sh                       # Offline distribution packager (tar.gz & zip)
└── README.md
```

---

## Skill Relationship Map (Kernel & Plugins)

### Core Principles
- **Micro-Kernel Architecture**: `rules/AGENTS.md` holds global negative constraints, invariants, token hygiene, and the YAGNI code generation ladder.
- **Zero Restatement**: Skills never duplicate global rules (tone, emoji, LaTeX minimization). Each skill inherits them cleanly.
- **Optional Handoffs**: Most relationships are conditional pointers (`Use X when <condition>`).
- **Six Hard Invariants**: Core gates that cannot be bypassed.
- **No Long Chains**: Avoid default multi-hop chains to protect context and token budgets.

### 0. Ownership (Single Source of Truth)

| Fact | Home | Not here |
| :--- | :--- | :--- |
| Tone, no emoji, LaTeX minimization, ASD-STE100, git/secrets, memory safety, temp files, backup expiry, strict `.gitignore` & index hygiene | `rules/AGENTS.md` §1 & §4 | Skills |
| YAGNI Code Generation Ladder, subagent delegation & Completion Contract | `rules/AGENTS.md` §1–§3 | Skills |
| Stop-the-line debugging triage & verify-and-stop completion | `debugging-and-error-recovery` | Ongoing loops, mid-plan pauses |
| Static code graph navigation, helper discovery, duplicate detection | `engram-first` (external `engram` repo) | Broad grep loops, full file reads |
| Python architecture, modern 3.12+ idioms (`uv`, `ruff`, `pyright`), and concurrency | `python-pro` | Profiling (`python-performance`), review (`code-review`) |
| Runtime, memory, and I/O profiling | `python-performance` | Accuracy/F1 KPI loops (`algorithm-optimization`) |
| Pytest suites, fixtures, mocks, golden-set audits | `python-testing` | Feature implementation (`python-pro`) |
| Tabular ETL and analytical SQL (Polars, DuckDB, PyArrow) | `polars-duckdb` | Statistical inference (`data-science`) |
| EDA, statistical inference, A/B testing, forecasting, ML | `data-science` | Charts (`data-visualization`), Dash (`plotly-dash`) |
| Plotly chart design, anti-overlap QA, SVG export | `data-visualization` | Narrative reporting (`technical-reporting`) |
| Interactive multi-page Dash apps and callbacks | `plotly-dash` | Static charts (`data-visualization`) |
| Saved formal Markdown (ADRs, benchmarks, Mermaid) & stakeholder Hook -> Ask | `technical-reporting` | HTML reports (`html-report`), raw EDA (`data-science`) |
| Single-file offline HTML reports, dual-theme & print CSS, CSP gate | `html-report` | Markdown reports, server-backed Dash apps |
| Operational/analytics dashboard UI, KPI strips, monitoring grids | `dashboard-design` | Generic web forms, standalone charts |
| Product UX shaping, Surface Mode (A/B/C), IA, 8-state contract | `ux-product-shaper` | Visual tokens (`design-system`), implementation |
| 3-tier W3C DTCG tokens, 13 archetypes, typography & layout grammar | `design-system` | UX research (`ux-product-shaper`), WCAG audit |
| WCAG 2.2 AA accessibility audit, keyboard/focus, ARIA, contrast | `ui-accessibility` | Visual style, token generation |
| Adversarial UI heuristic critique, Zen subtraction, steering | `ux-critic` | Code review (`code-review`), WCAG audit |
| Behavior-preserving local simplification & aggressive YAGNI tiers | `code-minimalism` | Cross-module refactor plans (`codebase-minimalism`) |
| Cross-module Fowler smells, `cut_loc` plans & semantic dedup | `codebase-minimalism` | Local edits (`code-minimalism`), merge review (`code-review`) |
| Multi-axis PR/diff review & repo hygiene gate | `code-review` | Implementation (`python-pro`, `rust-pro`) |
| Directory README contracts (Peanuts/Hay) & spec-vs-code drift | `codebase-contracts` | Feature specs (`spec-driven-design`) |
| Legacy API sunsetting, strangler & adapter migrations | `deprecation-migration` | Local dead-code cleanup only |
| Pre-commit/pre-push hook pipelines & `.gitignore` bloat catalogs | `precommit-initialization` | Application logic |
| Spec drafting, 7-lens brainstorm, Gate 1 & Gate 2 | `spec-driven-design` | Implementation, review verdicts |
| Five-lens Goldfish adversarial review & decision lock-in | `doubt-driven-development` | Routine edits, exploratory notes |
| External SOTA surveys, benchmarks & Context7 library docs | `tech-research` | Implementation |
| Measurable quality KPI loops (accuracy, F1, Hit@K) | `algorithm-optimization` | Runtime/memory profiling |
| Production Rust 2024+, Tokio concurrency & PyO3/Maturin FFI | `rust-pro` | Pure Python (`python-pro`) |
| Dart 3 & Flutter architecture, Riverpod/BLoC, GoRouter, UI, tests, CI | `flutter-pro` | Web UI (`design-system`) |

---

### 1. Standard Relationships Table

| Domain | Skill | Input | Output / Handoff | Mode |
| :--- | :--- | :--- | :--- | :--- |
| **Discovery** | **`tech-research`** | SOTA alternatives or version-sensitive docs | `spec-driven-design`, `doubt-driven-development`, `python-pro`, `technical-reporting` | Optional |
| **Discovery** | **`codebase-contracts`** | Unknown codebase state or stale docs | `spec-driven-design`, `code-review` (drift), `debugging-and-error-recovery` | Optional |
| **Decision** | **`spec-driven-design`** | Vague feature or open architecture | `doubt-driven-development`, `ux-product-shaper`, `python-pro`, `code-minimalism` | **Required before non-trivial build** |
| **Decision** | **`doubt-driven-development`** | Non-trivial choice or plan | `spec-driven-design`, `python-testing`, `code-review` | Conditional |
| **Implementation** | **`python-pro`** | Approved spec or Python task | `python-testing`, `python-performance`, `code-review` | **Required on Python merge** |
| **Implementation** | **`rust-pro`** | Rust crate, Tokio async, or PyO3 hotspot | `python-testing` (FFI parity), `code-review` | Optional (Rust) |
| **Implementation** | **`flutter-pro`** | Dart 3 / Flutter app or widget | `design-system`, `ui-accessibility`, `code-review` | Optional (Flutter) |
| **Testing** | **`python-testing`** | Python logic change | Pre-merge verification safety net -> `debugging-and-error-recovery` | **Required for logic changes** |
| **Hygiene** | **`precommit-initialization`** | Hook setup or `.gitignore` audit | `code-review`, `debugging-and-error-recovery` | Optional |
| **Cleanup** | **`code-minimalism`** | Bloat or nesting > 3 | `python-testing`, `code-review` | Optional |
| **Cleanup** | **`codebase-minimalism`** | Cross-module smells or duplicate DTOs | `code-minimalism`, `deprecation-migration`, `python-testing` | Optional |
| **Migration** | **`deprecation-migration`** | Legacy API/shim sunset | `python-testing`, `code-minimalism` | Optional |
| **QA & Debug** | **`debugging-and-error-recovery`** | Unexpected failure or completion gate | Emits proof and stops cleanly | **Mandatory on task finish** |
| **QA Gate** | **`code-review`** | PR/diff ready for merge | `codebase-contracts`, `ui-accessibility`, `code-minimalism` | **Required on merge path** |
| **ETL & Data** | **`polars-duckdb`** | Tabular CSV/Parquet/Arrow/SQL | `data-science`, `python-performance` | Optional |
| **Analysis** | **`data-science`** | Raw data, EDA, A/B, modeling | `data-visualization`, `technical-reporting`, `algorithm-optimization` | Optional |
| **Optimization** | **`algorithm-optimization`** | Quality KPI degradation on real data | `data-visualization`, `technical-reporting`, `html-report` | Optional |
| **Performance** | **`python-performance`** | Runtime/memory/I/O bottleneck | `rust-pro` (PyO3 hotspot), `python-pro` | Optional |
| **Visualization** | **`data-visualization`** | Validated metrics from `data-science` | `technical-reporting`, `html-report`, `plotly-dash`, `dashboard-design` | Optional |
| **Dashboard** | **`plotly-dash`** | Server-backed interactive data app | `python-testing`, `design-system`, `code-review` | Optional |
| **Reporting** | **`technical-reporting`** | Formal Markdown ADR/benchmark/brief | `html-report`, `data-visualization` | Optional |
| **HTML Output** | **`html-report`** | Single-file offline interactive HTML | `ui-accessibility`, `ux-critic`, `debugging-and-error-recovery` | Optional (blocking gates) |
| **UX Shaping** | **`ux-product-shaper`** | Product brief & constraints | `design-system`, `spec-driven-design`, `ux-critic` | **Required before UI design** |
| **Design System** | **`design-system`** | Brand & surface constraints | `dashboard-design`, `html-report`, `ui-accessibility` | Optional |
| **Dashboard UI** | **`dashboard-design`** | KPI monitoring or analytics layout | `design-system`, `data-visualization`, `ui-accessibility` | Optional |
| **Accessibility** | **`ui-accessibility`** | UI diff or shared/print HTML report | `code-review`, `design-system`, `debugging-and-error-recovery` | **Required for UI delivery** |
| **UX Critique** | **`ux-critic`** | Rendered UI or executive HTML report | `ux-product-shaper`, `design-system`, `ui-accessibility` | Optional |

---

### 2. Six Hard Invariants

1. **Non-trivial features** require an owner-approved spec from **`spec-driven-design`** (Gate 1 and Gate 2) before implementation. Mechanical changes are exempt.
2. **`technical-reporting`** must strictly use validated metrics from **`data-science`** (zero invented numbers).
3. **Behavior, public-API, or UI diffs** must pass **`code-review`** before merge. UI diffs also pass **`ui-accessibility`**. Shared or print HTML reports pass **`ui-accessibility`**; executive reports also pass **`ux-critic`**. If a spec or directory README documents the change, run **`codebase-contracts`** drift detection.
4. **Behavior modifications** require tests: Python -> **`python-testing`**; Rust -> crate tests; Dash -> integration tests.
5. **Subagent Delegation**: Only delegate non-trivial, modular tasks (`< ~100` lines stays in main thread); subagent deliverables require independent **peer-review** (`<= 2` rounds) before acceptance.
6. **Structural Complexity Limits**: Functions must maintain Cyclomatic Complexity `<= 10`, Cognitive Complexity `<= 15`, and Nesting Depth `<= 3`.

---

### 3. Execution Flowchart

```text
spec-driven-design
    ├─ approved spec ──► doubt-driven-development ──► python-pro / rust-pro / flutter-pro
    ├─ product shaping ──► ux-product-shaper ──► design-system ──► dashboard-design
    └─ alternatives ──► tech-research

python-pro / rust-pro / flutter-pro
    ├─ tests ──► python-testing ──► debugging-and-error-recovery (verify-and-stop)
    ├─ cleanup ──► code-minimalism / codebase-minimalism / deprecation-migration
    └─ merge gate ──► code-review (+ ui-accessibility for UI; precommit-initialization for hooks)

polars-duckdb ──► data-science
    ├─ KPI loop ──► algorithm-optimization
    ├─ charts ──► data-visualization ──► plotly-dash / dashboard-design
    └─ narrative ──► technical-reporting ──► html-report ──► ui-accessibility ──► ux-critic
```

---

### 4. Situational Quick Router

| Situation | Recommended Skill |
| :--- | :--- |
| Navigate callers, callees, impact, or reuse via `eg` | `engram-first` (in companion `engram` repo) |
| Turn a vague idea into an owner-approved design spec | **`spec-driven-design`** |
| Generate or audit directory README contracts (Peanuts/Hay) | **`codebase-contracts`** |
| Run a five-lens Goldfish review on a spec or plan | **`doubt-driven-development`** |
| Generate minimal code / avoid over-engineering / YAGNI | **`code-minimalism`** |
| Verify acceptance criteria and terminate cleanly (prevent loop) | **`debugging-and-error-recovery`** |
| Explore SOTA methods or look up version-sensitive library docs | **`tech-research`** |
| EDA, statistics, machine learning, A/B testing | **`data-science`** |
| High-performance ETL, Polars / DuckDB queries, Parquet / Arrow | **`polars-duckdb`** |
| Create clean Plotly charts with anti-overlap QA | **`data-visualization`** |
| Build operational KPI strips or monitoring dashboard layouts | **`dashboard-design`** |
| Build a server-backed multi-page dashboard / data app | **`plotly-dash`** |
| Present formal Markdown reports, ADRs, or stakeholder Hook -> Ask briefs | **`technical-reporting`** |
| Produce a single-file, interactive or print-ready HTML report | **`html-report`** |
| Shape product context, IA, user flows, and the 8-state contract | **`ux-product-shaper`** |
| Build or update 3-tier DTCG design tokens, themes, and component specs | **`design-system`** |
| Audit WCAG 2.2, keyboard, focus, contrast, and target size | **`ui-accessibility`** |
| Critique a rendered UI or executive HTML report and prescribe subtraction | **`ux-critic`** |
| Implement Python 3.12+ modules (`uv`, `ruff`, `pyright`, `asyncio`) | **`python-pro`** |
| Profile runtime latency, memory, or I/O bottlenecks | **`python-performance`** |
| Write Rust crates, Tokio async concurrency, or PyO3/Maturin extensions | **`rust-pro`** |
| Build Dart 3 / Flutter apps (Riverpod/BLoC, GoRouter, UI, tests, CI) | **`flutter-pro`** |
| Optimize quality / accuracy / KPI on real data | **`algorithm-optimization`** |
| Write or debug pytest suites | **`python-testing`** |
| Name Fowler code smells or cross-module `cut_loc` plans | **`codebase-minimalism`** |
| Set up pre-commit/pre-push hooks or `.gitignore` index hygiene | **`precommit-initialization`** |
| Review PR/diff before merge (correctness, safety, YAGNI) | **`code-review`** |
| Safely sunset or migrate legacy APIs/systems | **`deprecation-migration`** |

---

## Quality Assurance & Automated Tests

Run all verification suites:

```bash
# Repository schema, graph, and invariant tests (78 tests)
python3 -m pytest -n 4 tests/ -q
ruff check tests skills/*/scripts/*.py

# Benchmark harness & visualizer tests (56 tests)
cd benchmarks && uv run ruff check precept_bench tests && uv run pytest -n 4 -q

# Setup and offline packaging shell tests
bash tests/test_setup_script.sh
bash tests/test_package_script.sh
bash -n setup.sh package.sh tests/*.sh
```

---

## Offline Packaging (Air-gapped)

```bash
chmod +x package.sh
./package.sh
./package.sh --skills-only          # only skills.tar.gz and skills.zip
./package.sh --bundle-only          # only precept.tar.gz and precept.zip
DIST_DIR=/tmp/out ./package.sh      # custom output directory
```

Packages are built from `git archive HEAD`, so untracked and ignored files (`.zcode/`, `docs/`, `.env*`, caches) and `benchmarks/` (`.gitattributes` `export-ignore`) are excluded. Builds stage atomically before replacing previous archives.

Packages generated in `dist/`:
- **`dist/skills.tar.gz` & `dist/skills.zip`**: Standalone skills package.
- **`dist/precept.tar.gz` & `dist/precept.zip`**: Complete offline bundle (`skills/`, `rules/`, `assets/`, `tests/`, `setup.sh`, `LICENSE`, `README.md`, `COMPARISON.md`, `CHANGELOG.md`).

---

## License

Released under the [MIT License](LICENSE).
