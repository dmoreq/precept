# Precept vs Comparable Agent Skill & Rules Repositories

Snapshot verified via GitHub API on **2026-12-17**. Every claim below is grounded in inspected repository layouts, license metadata, and Precept's locked benchmark protocol (`benchmarks/PREREGISTRATION.md`, `prereg-v1`).

---

## 1. Landscape Matrix

| Repository | Stars (API 2026-12-17) | License | Core Scope & Scale | Compressed Kernel (`< 18 KB`) | Automated Invariant Tests | Preregistered 4-Arm Placebo Benchmark | Multi-Host & Air-Gapped Bundle |
| :--- | ---: | :--- | :--- | :---: | :---: | :---: | :---: |
| **Precept** | — | MIT | `13.7 KB` micro-kernel (`96` lines) + `28` graph-linked skills (`64` refs, `4` scripts) | **Yes** (`13.7 KB`) | **Yes** (`80` pytest + shell + `26` bench tests) | **Yes** (`prereg-v1`, `LOCK.json`, κ=`0.7711`) | **Yes** (`setup.sh` 7 hosts + `package.sh` zero-dep) |
| [`nagisanzenin/nonhuman`](https://github.com/nagisanzenin/nonhuman) | `284` (API 2026-12-19) | MIT | One token-efficiency skill (`3.1 KB`) + agentic cost benchmark (`16` SWE-Bench Pro tasks, `5` models) | **Yes** (`3.1 KB`) | Benchmark-submission validation only | Partial (Opus run preregistered; no placebo arm) | Claude Code, Codex, Antigravity, Gemini plugins + Cursor, Windsurf, Cline, Copilot, Kiro rule files |
| [`obra/superpowers`](https://github.com/obra/superpowers) | `339,206` | MIT | Agentic engineering methodology (`15` skills: TDD, debugging, worktrees) | No (plugin shims) | Yes (`tests/` sync, smoke, layout) | No | Multi-host plugins (no air-gapped bash bundle) |
| [`affaan-m/ECC`](https://github.com/affaan-m/ECC) | `323,951` | MIT | Harness optimization ecosystem (`328` skills, hooks, instincts, agents) | No (broad catalog) | Yes (`tests/` hooks, config, integration) | No | Multi-host (Node/plugin ecosystem) |
| [`anthropics/skills`](https://github.com/anthropics/skills) | `208,735` | — | Official reference `SKILL.md` catalog (`19` skills) + spec | No | No | No | Claude / open `agentskills.io` format |
| [`github/spec-kit`](https://github.com/github/spec-kit) | `155,908` | MIT | Spec-Driven Development CLI toolkit | No | Yes (`tests/`) | No | Multi-agent CLI (SDD-focused) |
| [`bmad-code-org/BMAD-METHOD`](https://github.com/bmad-code-org/BMAD-METHOD) | `56,876` | Custom | Agile multi-agent workflow framework (PM/Architect/Dev/QA) | No | Yes (`tests/` + workflow evals) | No (no placebo-controlled arm) | Multi-IDE (`npx` / Node) |
| [`vercel-labs/skills`](https://github.com/vercel-labs/skills) + [`agent-skills`](https://github.com/vercel-labs/agent-skills) | `43,947` / `36,013` | MIT / — | `npx skills` universal package manager + `14` React/Next.js skills | No | No (on `agent-skills`) | No | Broad host reach via `npx` (requires Node/network) |
| [`github/awesome-copilot`](https://github.com/github/awesome-copilot) | `42,187` | MIT | Community index (`476` skills, instructions, configurations) | No | No | No | GitHub Copilot focused |
| [`PatrickJS/awesome-cursorrules`](https://github.com/PatrickJS/awesome-cursorrules) | `41,244` | CC0-1.0 | Community `.cursorrules` / `.mdc` catalog | No | No | No | Cursor focused |
| [`agentsmd/agents.md`](https://github.com/agentsmd/agents.md) | `26,067` | MIT | Open `AGENTS.md` format specification (Linux Foundation) | Spec only (no pack) | N/A | N/A | Open standard (Precept implements it) |

---

## 2. Five Technical Differentiators of Precept

1. **Truncation-Safe Micro-Kernel (`13.7 KB`, Zero Restatement)**
   Host agents truncate or deprioritize oversized global rules files, and small models degrade when every prompt carries redundant prose. Precept keeps `rules/AGENTS.md` at `13,749` bytes (`96` lines) — compressed `44.3%` from `24.7 KB` — and forbids skills from restating kernel rules (`tests/test_invariants.py`).

2. **Causal 4-Arm Placebo-Controlled Benchmarking (`prereg-v1`)**
   Prompt packs rarely prove they outperform generic instruction padding of equal token length. `benchmarks/precept_bench/` evaluates every case across `bare`, `agents`, length-matched cross-cluster `placebo`, and `skill`, scored by a blinded cross-vendor judge (`google/gemini-3.6-flash`, Phase D `Cohen's kappa = 0.7711` at `88.67%` agreement on `n = 150`).

3. **Data-Driven Consolidation & Structural Graph Invariants**
   Precept pruned `44 -> 28` skills based on empirical session telemetry (`2,247` real sessions), enforcing `>= 2` incoming and outgoing `## Related Skills` handoffs, AST nesting depth `<= 3`, and strict HTML/CSP/accessibility gates across `80` repository invariant tests.

4. **Built-In Code-Graph Routing & Zen Minimalism Reporting Pipeline**
   `engram-first` routes static navigation (`callers`, `callees`, `impact`, `reuse`) through `eg` before broad file reads. Downstream reporting skills (`data-science`, `data-visualization`, `technical-reporting`, `html-report`, `ui-accessibility`, `ux-critic`) share one 3-tier token system and blocking structural validator (`check_html_report.py`).

5. **Zero-Dependency Multi-Host Bash Installer & Air-Gapped Packaging**
   `setup.sh` installs atomically with timestamped backups across 7 host ecosystems (`antigravity`, `claude`, `codex`, `grok`, `opencode`, `zed`, `zcode`, plus the `portable` `~/.agents/skills` root and `--project`) without Node.js or Python runtime dependencies. `package.sh` builds deterministic `tar.gz` and `zip` bundles directly from `git archive HEAD`.

---

## 3. Honest Trade-Offs: When to Choose Another Repository

Precept is opinionated around Python, Rust, Flutter/Dart, data science, and disciplined engineering governance. Other projects fit better when your constraints differ:

| Your Goal | Better Fit | Why |
| :--- | :--- | :--- |
| Lowest billed tokens per task from one small skill, measured in agent loops | [`nagisanzenin/nonhuman`](https://github.com/nagisanzenin/nonhuman) | Single `3.1 KB` skill with published cost results across five models; Precept has no published cost result yet (see `benchmarks/AGENTIC.md`). |
| Install single community skills on demand across 70+ harnesses | [`vercel-labs/skills`](https://github.com/vercel-labs/skills) | Purpose-built `npx skills` package manager with broad community registry. |
| Lightweight TDD/worktree process with maximum community adoption | [`obra/superpowers`](https://github.com/obra/superpowers) | Focused 15-skill engineering loop, native plugin shims, largest ecosystem mindshare. |
| Exhaustive Claude Code hooks, instincts, and subagent presets | [`affaan-m/ECC`](https://github.com/affaan-m/ECC) | Deep harness-specific hooks (`PreToolUse`/`PostToolUse`) and 328 specialized skills. |
| Dedicated Spec-Driven Development CLI workflow only | [`github/spec-kit`](https://github.com/github/spec-kit) | Standalone SDD scaffolding and templates without adopting a full skill pack. |
| GitHub Copilot-native community instructions | [`github/awesome-copilot`](https://github.com/github/awesome-copilot) | Largest curated index tailored specifically to Copilot custom instructions. |
| React / Next.js frontend performance & Vercel ecosystem | [`vercel-labs/agent-skills`](https://github.com/vercel-labs/agent-skills) | First-party React/Next.js guidance maintained by the framework authors. |

---

## 4. Empirical & Methodology Context

- **Open `AGENTS.md` Standard & Context-File Bloat**: Precept adopts the [`agentsmd/agents.md`](https://github.com/agentsmd/agents.md) convention while enforcing an empirical size ceiling (`< 18 KB`). In Precept's `dev` benchmark history, the uncompressed `24.7 KB` rules file caused `agents - bare` regressions on `gpt-5.4-nano` (`-7.7 pp` on `python-pro`, `-4.0 pp` on `code-minimalism`); compressing `rules/AGENTS.md` to `13.1 KB` eliminated those regressions (`82.4% vs 81.0%`, `89.7% vs 88.4%`, `95.0% vs 83.3%` in the `v5.0.0` regression check).
- **Placebo-Controlled Skill Evaluation**: Inspired by modular skill evaluation literature (e.g., *SkillsBench*) and clinical A/B methodology, `benchmarks/PREREGISTRATION.md` separates `dev` iteration from the SHA-256-locked `test` split (`LOCK.json`, `816` AB + `224` Routing, leakage `dev 0.9%` / `test 1.9%`), preventing overfitting to evaluation prompts.
