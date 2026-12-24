# Precept vs Comparable Agent Skill & Rules Repositories

Snapshot verified via GitHub API on **2026-12-17**. Every claim below is grounded in inspected repository layouts, license metadata, and Precept's benchmark protocol (`benchmarks/PREREGISTRATION.md`).

---

## 1. Landscape Matrix

| Repository | Stars (API 2026-12-17) | License | Core Scope & Scale | Compressed Kernel (`< 18 KB`) | Automated Invariant Tests | Outcome Benchmark | Multi-Host & Air-Gapped Bundle |
| :--- | ---: | :--- | :--- | :---: | :---: | :---: | :---: |
| **Precept** | — | MIT | `14.2 KB` micro-kernel (`96` lines) + `27` graph-linked skills (`63` refs, `4` scripts) | **Yes** (`14.2 KB`) | **Yes** (`78` pytest + shell + `137` bench tests) | Partial: 4 arms with a placebo; protocol is a draft, `test` not run, no gain shown in agent work | **Yes** (`setup.sh` 7 hosts + `package.sh` zero-dep) |
| [`nagisanzenin/nonhuman`](https://github.com/nagisanzenin/nonhuman) | `284` (API 2026-12-19) | MITNC-1.0 (since 2026-12-20) | One token-efficiency skill (`3.1 KB`) + agentic cost benchmark (`16` SWE-Bench Pro tasks, `6` models) | **Yes** (`3.1 KB`) | Benchmark-submission validation only | Yes: `18%` to `42%` lower token cost at equal or one more solved task than no skill (self-reported, one run per task, no placebo) | Claude Code, Codex, Antigravity, Gemini plugins + Cursor, Windsurf, Cline, Copilot, Kiro rule files |
| [`obra/superpowers`](https://github.com/obra/superpowers) | `339,206` | MIT | Agentic engineering methodology (`15` skills: TDD, debugging, worktrees) | No (plugin shims) | Yes (`tests/` sync, smoke, layout) | Behavioural eval lab on real agents ([`superpowers-evals`](https://github.com/prime-radiant-inc/superpowers-evals)); we found no published with/without result | Multi-host plugins (no air-gapped bash bundle) |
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

1. **Small Rules File (`14.2 KB`, Zero Restatement)**
   Some hosts truncate oversized global rules files. In our tests a long system prompt also made GPT-5.4 nano open fewer skills; stronger models were not tested without the rules. Precept keeps `rules/AGENTS.md` at `14,173` bytes (`96` lines) — compressed `42.6%` from `24.7 KB` — and forbids skills from restating kernel rules (`tests/test_invariants.py`).

2. **4-Arm Placebo-Controlled Benchmark Design**
   Prompt packs rarely prove they outperform generic instruction padding of equal token length. `benchmarks/precept_bench/` evaluates every case across `bare`, `agents`, length-matched cross-cluster `placebo`, and `skill`, scored by a blinded cross-vendor judge (`google/gemini-3.6-flash`, `Cohen's kappa = 0.7711` against a second AI rater, not a person, on `n = 150`). The design is the difference, not the outcome: the confirmatory `test` split has not been run, and no study here shows better agent results.

3. **Smaller Catalog & Structural Graph Invariants**
   Precept went from `44` to `27` skills, guided by skill use in `2,247` of the author's sessions (data not published). Tests enforce `>= 2` incoming and outgoing `## Related Skills` handoffs, AST nesting depth `<= 3`, and strict HTML/CSP/accessibility gates across `78` repository invariant tests.

4. **Built-In Code-Graph Routing & Zen Minimalism Reporting Pipeline**
   Code-graph routing (`engram-first`) lives in the companion `engram` repository so CLI/MCP flags stay single-sourced. Downstream reporting skills (`data-science`, `data-visualization`, `technical-reporting`, `html-report`, `ui-accessibility`, `ux-critic`) share one 3-tier token system and blocking structural validator (`check_html_report.py`).

5. **Zero-Dependency Multi-Host Bash Installer & Air-Gapped Packaging**
   `setup.sh` installs atomically with timestamped backups across 7 host ecosystems (`antigravity`, `claude`, `codex`, `opencode`, `pi`, `zed`, `zcode`, plus the `portable` `~/.agents/skills` root and `--project`) without Node.js or Python runtime dependencies. `package.sh` builds deterministic `tar.gz` and `zip` bundles directly from `git archive HEAD`.

---

## 3. Honest Trade-Offs: When to Choose Another Repository

Precept is opinionated around Python, Rust, Flutter/Dart, data science, and disciplined engineering governance. Other projects fit better when your constraints differ:

| Your Goal | Better Fit | Why |
| :--- | :--- | :--- |
| Lowest billed tokens per task from one small skill, measured in agent loops | [`nagisanzenin/nonhuman`](https://github.com/nagisanzenin/nonhuman) | Single `3.1 KB` skill with published cost results across six models (license is not plain MIT); Precept's own agent studies measured `1.65x` cost with skills (`3` of `27` skills) and `1.14x` to `1.51x` with rules plus skills on four agents, with no score gain, on tasks that were too easy to show one (see `benchmarks/AGENTIC.md`). |
| Install single community skills on demand across 70+ harnesses | [`vercel-labs/skills`](https://github.com/vercel-labs/skills) | Purpose-built `npx skills` package manager with broad community registry. |
| Lightweight TDD/worktree process with maximum community adoption | [`obra/superpowers`](https://github.com/obra/superpowers) | Focused 15-skill engineering loop, native plugin shims, largest ecosystem mindshare. |
| Exhaustive Claude Code hooks, instincts, and subagent presets | [`affaan-m/ECC`](https://github.com/affaan-m/ECC) | Deep harness-specific hooks (`PreToolUse`/`PostToolUse`) and 328 specialized skills. |
| Dedicated Spec-Driven Development CLI workflow only | [`github/spec-kit`](https://github.com/github/spec-kit) | Standalone SDD scaffolding and templates without adopting a full skill pack. |
| GitHub Copilot-native community instructions | [`github/awesome-copilot`](https://github.com/github/awesome-copilot) | Largest curated index tailored specifically to Copilot custom instructions. |
| React / Next.js frontend performance & Vercel ecosystem | [`vercel-labs/agent-skills`](https://github.com/vercel-labs/agent-skills) | First-party React/Next.js guidance maintained by the framework authors. |

---

## 4. Empirical & Methodology Context

- **Open `AGENTS.md` Standard & Context-File Bloat**: Precept adopts the [`agentsmd/agents.md`](https://github.com/agentsmd/agents.md) convention while enforcing an empirical size ceiling (`< 18 KB`). In Precept's `dev` runs on `gpt-5.4-nano`, the `24.7 KB` rules file scored below no rules on `python-pro` (`-7.7 pp`) and `code-minimalism` (`-4.0 pp`), with `30` cases each. With the shorter file, in the wording that was kept, the differences were `-0.8 pp` and `+0.2 pp` on `20` cases each: no gain. That wording was the better of two candidates, and the one before it gave `-7.3 pp` and `-0.2 pp`. An earlier version of this page claimed a recovery from a check with unequal sets of cases.
- **Placebo-Controlled Skill Evaluation**: Inspired by modular skill evaluation literature (e.g., *SkillsBench*) and clinical A/B methodology, `benchmarks/PREREGISTRATION.md` separates `dev` iteration from the SHA-256-locked `test` split (`LOCK.json`, `756` AB + `215` Routing, leakage `dev 1.0%` / `test 1.9%`), preventing overfitting to evaluation prompts.
