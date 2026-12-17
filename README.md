<p align="center">
  <img src="assets/brand/cover.svg" alt="Precept — Portable Rules Kernel &amp; Skill Catalog" width="100%">
</p>

Precept is a portable rules kernel and skill pack for coding agents (formerly agent-grimoire / agent-skills). It installs one `AGENTS.md` and a curated skill catalog to Antigravity, Claude Code, Grok, Codex, Zed, OpenCode, and ZCode.

---

## Repository Structure

```text
precept/
├── rules/
│   └── AGENTS.md                    # Global agent behavioral directives & kernel standards
├── skills/
│   ├── algorithm-optimization/        # Systematic KPI & algorithm improvement loop (+ 4 references)
│   ├── code-minimalism/               # YAGNI-first minimalist code & behavior-preserving simplification (+ 2 references)
│   ├── code-review/                   # Multi-axis review + YAGNI/bloat/hygiene gate (Adaptive Depth) (+ 4 references)
│   ├── codebase-contracts/            # Peanuts/Hay README contracts + spec/code drift audit (+ 1 reference)
│   ├── codebase-minimalism/           # Cross-module excess-LOC & Fowler code-smell refactor plans (+ 3 references, 2 scripts)
│   ├── dashboard-design/              # Clean, honest dashboard UI, KPI strips & monitoring grids (+ 10 references)
│   ├── data-science/                  # EDA, modeling, statistics, causal inference & A/B (+ 1 reference, script)
│   ├── data-visualization/            # Plotly-first charts, layout optimization & anti-overlap QA
│   ├── debugging-and-error-recovery/  # Stop-the-line failure triage & debugging-and-error-recovery termination (+ 3 references)
│   ├── deprecation-migration/         # Safe removal, replacement & sunsetting of legacy APIs (+ 2 references)
│   ├── design-system/                 # 3-tier DTCG tokens, component specs & dual themes (+ 2 references)
│   ├── doubt-driven-development/      # Adversarial review of non-trivial architectural choices (+ 1 reference)
│   ├── engram-first/                  # Fast code-intelligence routing (eg CLI & engram MCP)
│   ├── flutter-pro/                   # Dart 3 & Flutter architecture, state, GoRouter, UI/a11y, tests & CI (+ 8 references)
│   ├── html-report/                   # Single-file HTML reports, visual gate & print-ready PDF (+ 2 references, script)
│   ├── plotly-dash/                   # Interactive Python data apps with Plotly Dash
│   ├── polars-duckdb/                 # High-performance DataFrame & local SQL ETL (+ 1 reference)
│   ├── precommit-initialization/      # Multi-stage git hooks, .gitignore hygiene & security gates (+ 4 references)
│   ├── python-performance/            # Profile-driven runtime, memory & I/O optimization (+ 1 reference)
│   ├── python-pro/                    # Modern Python 3.12+, architecture layout & concurrency (+ 4 references)
│   ├── python-testing/                # Pytest strategies, fixtures, mocks & golden-set audits (+ 2 references)
│   ├── rust-pro/                      # Production Rust 2024+, Tokio async & PyO3/Maturin FFI (+ 2 references)
│   ├── spec-driven-design/            # 6-lens brainstorm + Zero-Decision spec drafting (+ 1 reference)
│   ├── tech-research/                 # SOTA survey, benchmark comparison & Context7 library docs (+ 1 reference)
│   ├── technical-reporting/           # Saved formal Markdown (ADRs, benchmarks) & Hook->Ask briefs (+ 2 references)
│   ├── ui-accessibility/              # WCAG 2.2 audits, keyboard/focus & ARIA (+ 1 reference)
│   ├── ux-critic/                     # Heuristic and visual critique, Zen subtraction & steering (+ 1 reference)
│   └── ux-product-shaper/             # Surface Mode, IA & 8-state product contracts (+ 1 reference)
├── assets/
│   ├── icon.svg                     # Project icon discovered by OpenCode/Rune (mirror of brand/icon.svg)
│   └── brand/                       # Cover banner, P monogram icon, PNG derivatives
├── tests/                           # Automated schema validation & invariant verification
├── scripts/
│   ├── clean-backups.sh             # Reclaim expired untracked agent backup files (> 24h)
│   └── install-tools.sh             # Opt-in CLI tool status check and Homebrew installer
├── setup.sh                         # Unified setup (installs all 28 skills by default; see --help)
├── package.sh                       # Offline distribution packager (tar.gz & zip)
├── CHANGELOG.md                     # Keep a Changelog version history & release notes
└── README.md
```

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
| **`debugging-and-error-recovery`** | Stop-the-line triage (reproduce, localize, reduce, fix, guard) and disciplined debugging-and-error-recovery completion protocol. |
| **`deprecation-migration`** | Safely sunset, replace, and migrate legacy APIs/systems using Strangler, Adapter, and Feature Flags. |
| **`design-system`** | Build minimalist 3-tier W3C DTCG tokens, 13 curated archetypes, 4 typographic voices, 6 layout geometries, and dual themes. |
| **`doubt-driven-development`** | Adversarial review to stress-test high-risk decisions and uncover unstated assumptions. |
| **`engram-first`** | Routing policy for code agents with the `eg` code index: callers, callees, impact, paths, helper search, reuse, and memory. |
| **`flutter-pro`** | End-to-end Dart 3 & Flutter engineering: sealed classes, Riverpod/BLoC, GoRouter, adaptive UI/a11y, tests, Impeller, CI. |
| **`html-report`** | Single-file, self-contained HTML reports with blocking visual gate, 13 presets, dual-theme tokens, and print/PDF fidelity. |
| **`plotly-dash`** | Production-grade Plotly Dash apps with modular layouts, disciplined callbacks, state hygiene & performance. |
| **`polars-duckdb`** | High-performance tabular data wrangling, ETL, and analytical SQL with Polars, DuckDB, PyArrow, and Pandas 2.x. |
| **`precommit-initialization`** | Initialize and maintain pre-commit/pre-push hooks, `.gitignore` index hygiene, and security gates across stacks. |
| **`python-performance`** | Measure-first, profile-driven optimization with `cProfile`, `py-spy`, `scalene`, and `memray`. |
| **`python-pro`** | Implement/modernize Python modules (`uv`, `ruff`, `pyright`), framework/layout architecture, and `asyncio`/threads/processes. |
| **`python-testing`** | Pytest strategies, focused fixtures, boundary mocking, async/property tests, and golden-set audits. |
| **`rust-pro`** | Production Rust (Edition 2024 / rustc 1.85+), Tokio structured concurrency/channels, and PyO3/Maturin native extensions. |
| **`spec-driven-design`** | Turn a concept into an owner-approved spec with six-lens brainstorm, Gate 1/Gate 2, and Zero-Decision drafting. |
| **`tech-research`** | SOTA methods, benchmark comparison, and version-sensitive library/API doc lookup via Context7 MCP. |
| **`technical-reporting`** | Saved formal markdown (benchmarks, ADRs, Mermaid, asset paths) and validated stakeholder Hook -> Ask narratives. |
| **`ui-accessibility`** | Audit WCAG 2.2 AA, keyboard and focus models, ARIA, contrast, target size, and reduced motion. |
| **`ux-critic`** | Red-team rendered UI with Dieter Rams, heuristic critique, 5-axis design compliance, and intentional subtraction pass. |
| **`ux-product-shaper`** | Spec-design-driven UI/UX discovery: 5-axis design alignment, Surface Mode (A/B/C), layout geometry, and 8-state contract. |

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
| Tone, no emoji, LaTeX minimization, ASD-STE100, git/secrets, memory safety, temp files, backup expiry, strict .gitignore & index hygiene | `rules/AGENTS.md` §1 & §4 | Skills |
| YAGNI Code Generation Ladder (stdlib/native first) | `rules/AGENTS.md` §2 | Skills (kernel-wide) |
| Verify-and-Stop & Completion Contract (single-change stop vs multi-phase continuation) | `rules/AGENTS.md` §3 + `debugging-and-error-recovery` | Ongoing loops, mid-plan pauses |
| Stop-the-line debugging triage | `debugging-and-error-recovery` | Green-suite termination (`debugging-and-error-recovery`) |
| Static code graph navigation, helper discovery, duplicate detection | `engram-first` | Broad grep loops, full file reads |
| Subagent delegation, parallel planning & peer-review | `rules/AGENTS.md` §1 | Skills |
| Skip formal reports; tables first; date-prefixed files | `rules/AGENTS.md` §5 stub | Full viz encyclopedias |
| Aggressive YAGNI intensity tiers (`lite` / `full` / `ultra`) | `code-minimalism` | `AGENTS.md` |
| Over-engineering & bloat review checklist | `code-review` | `AGENTS.md` |
| Saved Markdown, Mermaid allowlist, asset paths | `technical-reporting` | HTML reports, Plotly, QBR narrative |
| Single-file HTML layout, dual-theme and print CSS, client-side filtering | `html-report` | Markdown reports, chart design, server apps |
| Product UI visual design, 3-tier tokens, component specs, responsive layout | `design-system` | Markdown reports, chart design, UX research |
| Operational/analytics dashboard layout, KPI strips, first-glance monitoring | `dashboard-design` | Generic web forms, single charts, raw reports |
| UX research, Surface Mode, IA, 8-state contract | `ux-product-shaper` | Visual design, implementation |
| WCAG 2.2, keyboard/focus, accessibility audit | `ui-accessibility` | Visual style, token generation |
| Adversarial UI critique, heuristic evaluation, steering vocabulary | `ux-critic` | Implementation, code review |
| Minimalism Art Style and YAGNI doctrine for UI | `design-system` + `ux-product-shaper` | Accessibility invariants, backend architecture |
| Plotly chart type, anti-overlap, SVG/Kaleido | `data-visualization` | Reporting, Dash figure restatement |
| Stakeholder Hook → Ask | `technical-reporting` | Analysis |
| High-volume CSV/Parquet ETL, Polars/DuckDB query mechanics | `polars-duckdb` | `data-science`, `python-performance` |
| EDA / inference / A/B / forecasting | `data-science` | Charts, Dash, SOTA survey |
| External SOTA / papers / benchmarks | `tech-research` | Implementation |
| Quality KPIs on real cases | `algorithm-optimization` | Runtime profiling |
| Framework, layout, ADR | `python-pro` | Executor choice |
| Implement Python (typing, uv, ruff) | `python-pro` | Review, profiling, architecture |
| asyncio vs threads vs processes | `python-pro` | Framework choice |
| Runtime / memory / I/O profiling | `python-performance` | Accuracy/F1 loops |
| pytest, mocks, regression tests | `python-testing` | Feature implementation |
| PyO3 / Maturin / GIL | `rust-pro` | Unprofiled rewrites |
| Dash callbacks, Store, pages | `plotly-dash` | Static Plotly charts |
| Rust types, errors, unsafe | `rust-pro` | Tokio task design |
| Tokio structured concurrency | `rust-pro` | Sync Rust |
| Merge quality gate | `code-review` | Other skill YAML |
| Fowler smell catalog and structural candidates | `codebase-minimalism` | Correctness review (`code-review`), local rewrite (`code-minimalism`), semantic duplication (`codebase-minimalism`) |
| Flutter MVVM layers, Repository/Service, `Result<T>` | `flutter-pro` | Widget code, state management skill choice |
| Dart 3 idioms, Effective Dart, strict analysis | `flutter-pro` | Widget code, test structure |
| Flutter testing strategy (Fakes, golden, integration) | `flutter-pro` | Feature implementation |
| Behavior-preserving cleanup of existing code | `code-minimalism` | Redesign / generation |
| Sunset / strangler | `deprecation-migration` | Local dead-code only |
| Adversarial lock-in of a decision | `doubt-driven-development` | Every research note |
| Five-lens Goldfish review dispatch and reconciliation | `doubt-driven-development` + `references/goldfish-review-lenses.md` | Ad-hoc code review |
| Spec drafting, brainstorm lenses, Gate 1 and Gate 2 | `spec-driven-design` | Implementation, review verdicts |
| Directory README contracts, Peanuts/Hay, drift audit | `codebase-contracts` | Feature specs, diff review |
| Cross-module semantic duplication audit and `Legacy -> Canonical` map | `codebase-minimalism` | YAGNI-on-write (`code-minimalism`), local nesting (`code-minimalism`), public sunset (`deprecation-migration`) |
| Live library docs | `tech-research` | SOTA comparison |

---

### 1. Standard Relationships Table

| Domain | Skill | Input | Output / Handoff | Mode |
| :--- | :--- | :--- | :--- | :--- |
| **Discovery** | **`tech-research`** | Need version-sensitive docs/API | `python-pro`, `python-pro`, `polars-duckdb`, `plotly-dash`, `tech-research` | Optional |
| **Discovery** | **`codebase-contracts`** | Unknown codebase state or stale docs | `spec-driven-design` (ground the spec); `code-review` (contract drift); `debugging-and-error-recovery` | Optional |
| **Cleanup / Dedup** | **`codebase-minimalism`** | Multi-module shadow flags, reinvented helpers, or DTO clones | Harvest summary + canonical map; `code-minimalism` (YAGNI-on-write); `deprecation-migration` (public sunset); `python-testing`; `debugging-and-error-recovery` | Optional |
| **Discovery** | **`tech-research`** | Need SOTA, alternatives, trade-offs | `spec-driven-design` (turn evidence into a spec); `doubt-driven-development` (to lock); `deprecation-migration` (replace legacy); `technical-reporting` (formal report) | Optional |
| **Decision** | **`spec-driven-design`** | Vague feature or open architecture | `doubt-driven-development` (five-lens review); `ux-product-shaper` (product shaping); `python-pro`; `code-minimalism` | **Required before non-trivial implementation** |
| **Decision** | **`doubt-driven-development`** | Non-trivial choice from research/architecture | `spec-driven-design` (audited spec); `ux-critic` (rendered-UI critique); `python-testing` (lock risks into tests); `code-review` (via implementation) | Optional, conditional |
| **Design** | **`code-minimalism`** | Code creation or bloat reduction (/minimal, /ponytail) | `debugging-and-error-recovery` (verify completion); `code-review` (merge gate) | Optional |
| **Execution** | **`debugging-and-error-recovery`** | Implementation complete | Emits proof and stops; prevents runaway loops | Mandatory on task finish |
| **Migration** | **`deprecation-migration`** | Zombie/legacy code from review | `python-testing` (verify compatibility); `code-minimalism` (clean shims); `design-system` (retire tokens/components) | Optional |
| **ETL & Data** | **`polars-duckdb`** | Tabular datasets (CSV, Parquet, Arrow, SQL) | `data-science` (analysis & ML); `python-performance` | Optional |
| **Analysis** | **`data-science`** | Raw data, EDA, modeling, statistics, A/B | `data-visualization` (charts); `technical-reporting` (narrative); `technical-reporting` | Optional / Required* |
| **Visualization** | **`data-visualization`** | Metrics/insights from `data-science` | `plotly-dash`, `html-report`, `technical-reporting`, `technical-reporting`, `ui-accessibility` (audit) | Optional |
| **Dashboard** | **`plotly-dash`** | Figures from `data-visualization`; pipeline from `data-science` | `python-testing` (callback test); `code-review` (merge gate); `html-report` (static single file); `design-system` (tokens) | Optional |
| **Narrative** | **`technical-reporting`** | Validated insights from `data-science` | Embedded in `technical-reporting` or `html-report` with `data-visualization` charts | **Required input from `data-science`** |
| **Reporting** | **`technical-reporting`** | Formal Markdown results from research, data science, optimization | Complete Markdown report with Mermaid/SVG assets; `html-report` for single-file HTML | Optional presentation |
| **HTML Output** | **`html-report`** | Validated content and exported figures | Single-file HTML with inline CSS/JS/SVG and print CSS; consumes `design-system` tokens; blocked until the structural check, desktop/mobile/print visual inspection, shared/print `ui-accessibility`, and executive `ux-critic` gates pass | Optional presentation |
| **UX Shaping** | **`ux-product-shaper`** | Feature spec, audience, and constraints | `PRODUCT.md` with Surface Mode, IA, and 8-state contract; `design-system` | **Required before UI design** |
| **Design System** | **`design-system`** | Product brief and brand constraints | `DESIGN.md`, `tokens.css/json`, component specs; `html-report`/`plotly-dash` implementation; `ui-accessibility` audit | Optional |
| **Accessibility** | **`ui-accessibility`** | Implemented UI, design tokens, and shared HTML reports | WCAG 2.2 audit report; `code-review` merge gate; `debugging-and-error-recovery` | **Required for UI delivery** |
| **UX Critique** | **`ux-critic`** | Rendered screenshots, HTML reports, and design system | Heuristic critique report and steering commands; `debugging-and-error-recovery` | Optional |
| **Architecture** | **`python-pro`** | Framework choice, layout, ADR | `python-pro` (implement); `python-pro` (executor choice) | Optional |
| **Implementation** | **`python-pro`** | Design from patterns or feature request | `python-testing` (test suite); `code-review` (merge gate) | **Required on merge path** |
| **Concurrency** | **`python-pro`** | Concurrency model choice | `python-performance` (measured profiling); `python-testing` | Optional |
| **Performance** | **`python-performance`** | Bottleneck runtime/memory/I/O | `rust-pro` (CPU hotspot); `python-pro`; `algorithm-optimization` | Optional |
| **Native Extension**| **`rust-pro`** | CPU hotspot profiled from Python | `python-testing` (parity tests); `code-review` | Optional (Rust skill) |
| **Rust Dev** | **`rust-pro`** | Rust service/crate implementation | `rust-pro` (async Tokio); `code-review` | Optional (Rust skill) |
| **Rust Concurrency**| **`rust-pro`** | Tokio, channels, streams | `rust-pro`; `code-review` | Optional (Rust skill) |
| **Optimization** | **`algorithm-optimization`** | KPI/quality degradation on real data | `data-visualization` (charts); `technical-reporting` or `html-report` (saved deliverable) | Optional |
| **Testing** | **`python-testing`** | Logic change from `python-pro` or cleanup | Pre-merge verification safety net | **Required for logic changes** |
| **Debug** | **`debugging-and-error-recovery`** | Unexpected failure whose cause is unknown | Reduced case + regression guard; `python-testing`; `debugging-and-error-recovery` | Optional |
| **Cleanup** | **`code-minimalism`** | Deep nesting, Cyclomatic/Cognitive complexity flagged | Verified by tests; returned to `code-review` | Optional |
| **Smells** | **`codebase-minimalism`** | Named Fowler smells in a Python tree or a review | Candidate table; `code-minimalism` for a rewrite; `codebase-minimalism` for semantic duplication; `debugging-and-error-recovery` | Optional |
| **QA Gate** | **`code-review`** | PR/diff from implementation or refactoring | Merged when passing six review axes and complexity gates; `codebase-contracts` for drift; `ui-accessibility` for UI review; `html-report` for an HTML audit page | **Required on merge path** |
| **Flutter Architecture** | **`flutter-pro`** | New Flutter project or feature | `flutter-pro` (language); `flutter-pro` (state); `flutter-pro` (tests); `flutter-pro` (models) | Optional |
| **Dart Idioms** | **`flutter-pro`** | Writing or reviewing Dart code | `code-review` (merge gate); `flutter-pro` (architecture) | Optional |
| **Flutter State** | **`flutter-pro`** | Feature state design | `flutter-pro` (widgets); `flutter-pro` (tests) | Optional |
| **Flutter UI** | **`flutter-pro`** | Screen or widget creation | `flutter-pro` (state); `design-system` (tokens); `ui-accessibility` (audit) | Optional |
| **Flutter Navigation** | **`flutter-pro`** | Route setup or deep linking | `flutter-pro` (auth guards); `flutter-pro` (handlers) | Optional |
| **Flutter Performance** | **`flutter-pro`** | UI jank or memory issues | `flutter-pro` (composition); `flutter-pro` (frame tests) | Optional |
| **Flutter Testing** | **`flutter-pro`** | Test coverage for Flutter/Dart | `debugging-and-error-recovery` (decisive check); `code-review` (merge gate) | **Required on Flutter merge path** |
| **Flutter Release** | **`flutter-pro`** | Codegen, flavors, or release build | `flutter-pro` (models); `flutter-pro` (release tests) | Optional |

---

### 2. Six Hard Invariants

1. **Non-trivial features** require an owner-approved spec from **`spec-driven-design`** (Gate 1 and Gate 2) before implementation. Mechanical changes are exempt.
2. **`technical-reporting`** must strictly use validated metrics from **`data-science`** (zero invented numbers).
3. **Behavior, public-API, or UI diffs** must pass **`code-review`** before merge. UI diffs also pass **`ui-accessibility`**. Shared or print HTML reports pass **`ui-accessibility`**; executive reports also pass **`ux-critic`**. If a spec or directory README documents the change, run **`codebase-contracts`** drift detection.
4. **Behavior modifications** require tests: Python → **`python-testing`**; Rust → crate tests; Dash → integration tests.
5. **Subagent Delegation**: Only delegate non-trivial, modular tasks (< ~100 lines stays in main thread); subagent deliverables require independent **peer-review** (<= 2 rounds) before acceptance.
6. **Structural Complexity Limits**: Functions must maintain Cyclomatic Complexity <= 10, Cognitive Complexity <= 15, and Nesting Depth <= 3.

---

### 3. Execution Flowchart

```text
tech-research
    └─ docs on demand ─► python-pro / python-pro / polars-duckdb / plotly-dash / tech-research

codebase-contracts
    ├─ current contracts ─► spec-driven-design
    ├─ drift report ─► code-review
    └─ verified contracts ─► debugging-and-error-recovery

codebase-minimalism
    ├─ YAGNI-on-write finding ─► code-minimalism
    ├─ public/facade canonical ─► deprecation-migration
    ├─ characterization tests ─► python-testing
    └─ harvest table done ─► debugging-and-error-recovery

spec-driven-design
    ├─ approved spec ─► doubt-driven-development (five-lens review)
    ├─ product shaping ─► ux-product-shaper
    ├─ architecture ─► python-pro
    ├─ scope trim ─► code-minimalism
    └─ alternatives evidence ─► tech-research

tech-research
    ├─ chosen direction ─► spec-driven-design
    ├─ options/evidence ─► algorithm-optimization
    ├─ decision to lock ─► doubt-driven-development
    ├─ replace legacy ─► deprecation-migration
    └─ formal write-up ─► technical-reporting

doubt-driven-development
    ├─ spec to audit ─► spec-driven-design
    ├─ missing alternatives ─► tech-research
    ├─ bloat finding ─► code-minimalism
    ├─ actionable risks ─► python-testing
    └─ stable decision ─► implementation ─► code-review

html-report
    ├─ input from ─► technical-reporting / data-visualization / plotly-dash / technical-reporting / algorithm-optimization / code-review / design-system
    ├─ Markdown alternative ─► technical-reporting
    ├─ chart design and export ─► data-visualization
    ├─ server-backed app ─► plotly-dash
    ├─ design tokens ─► design-system
    ├─ shared/print review ─► ui-accessibility
    ├─ executive critique ─► ux-critic
    ├─ decision narrative ─► technical-reporting
    └─ final artifact check ─► debugging-and-error-recovery

ux-product-shaper
    ├─ product brief ─► design-system
    ├─ requirements evidence ─► spec-driven-design
    └─ rendered critique ─► ux-critic

design-system
    ├─ tokens and specs ─► html-report / plotly-dash / python-pro
    ├─ legacy retirement ─► deprecation-migration
    ├─ accessibility audit ─► ui-accessibility
    └─ component findings ─► ux-critic

ui-accessibility
    ├─ findings ─► code-review
    ├─ contrast and focus fixes ─► design-system
    └─ final gate ─► debugging-and-error-recovery

ux-critic
    ├─ product mode check ─► ux-product-shaper
    ├─ design findings ─► design-system
    ├─ accessibility blocker ─► ui-accessibility
    ├─ decision challenge ─► doubt-driven-development
    └─ final gate ─► debugging-and-error-recovery

code-minimalism (YAGNI ladder)
    ├─ create minimum diff ─► debugging-and-error-recovery
    └─ audit diff ─► code-review

data-science
    ├─ charts ─► data-visualization
    ├─ narrative ─► technical-reporting
    ├─ KPI loop ─► algorithm-optimization
    └─ formal report ─► technical-reporting


python-pro
    ├─ implement ─► python-pro
    └─ executor choice ─► python-pro

python-pro
    ├─ tests ─► python-testing ─► debugging-and-error-recovery
    └─ merge gate ─► code-review

code-review
    ├─ fix code ─► python-pro
    ├─ reduce complexity ─► code-minimalism
    ├─ name Fowler smells ─► codebase-minimalism
    ├─ trim bloat ─► code-minimalism
    ├─ check documented contracts ─► codebase-contracts
    ├─ UI and WCAG review ─► ui-accessibility
    ├─ HTML audit page ─► html-report
    └─ sunset legacy ─► deprecation-migration
```

---

### 4. Situational Quick Router

| Situation | Recommended Skill |
| :--- | :--- |
| Turn a vague idea into an owner-approved design spec | **`spec-driven-design`** |
| Generate or audit directory README contracts (Peanuts/Hay) | **`codebase-contracts`** |
| Run a five-lens Goldfish review on a spec or plan | **`doubt-driven-development`** |
| Generate minimal code / avoid over-engineering / YAGNI | **`code-minimalism`** |
| Verify acceptance criteria and terminate cleanly (prevent loop) | **`debugging-and-error-recovery`** |
| Explore SOTA methods, evaluate technical alternatives | **`tech-research`** |
| Adversarial review of a high-risk architectural decision | **`doubt-driven-development`** |
| EDA, statistics, machine learning, A/B testing | **`data-science`** |
| High-performance ETL, Polars / DuckDB queries, Parquet / Arrow | **`polars-duckdb`** |
| Create clean Plotly charts with anti-overlap QA | **`data-visualization`** |
| Build a server-backed multi-page dashboard / data app | **`plotly-dash`** |
| Present data insights to business stakeholders | **`technical-reporting`** |
| Produce a single-file, interactive or print-ready HTML report | **`html-report`** |
| Shape product context, IA, user flows, and the 8-state contract | **`ux-product-shaper`** |
| Build or update design tokens, themes, and component specs | **`design-system`** |
| Apply Minimalism/YAGNI to a UI (tokens, typography, chrome) | **`design-system`** |
| Audit WCAG 2.2, keyboard, focus, contrast, and target size | **`ui-accessibility`** |
| Audit a shared or print-ready HTML report for WCAG | **`ui-accessibility`** |
| Critique a rendered UI and prescribe design steering | **`ux-critic`** |
| Audit UI for unrequested chrome or premature abstraction | **`ux-critic`** |
| Critique an executive or decision HTML report | **`ux-critic`** |
| Write durable Markdown report / ADR / Mermaid diagram | **`technical-reporting`** |
| Choose Python framework, project layout, ADR | **`python-pro`** |
| Implement Python 3.12+ features (uv, ruff, pyright) | **`python-pro`** |
| Select concurrency model (asyncio vs threads vs processes) | **`python-pro`** |
| Profile latency, memory, or CPU bottlenecks | **`python-performance`** |
| Write Rust crate / performance-critical logic | **`rust-pro`** (+ `rust-pro` if async) |
| Build PyO3 / Maturin extension for Python hotspot | **`rust-pro`** |
| Optimize quality / accuracy / KPI on real data | **`algorithm-optimization`** |
| Write or debug pytest suites | **`python-testing`** |
| Unexpected failure; cause not yet known | **`debugging-and-error-recovery`** |
| Refactor working code to reduce nesting/complexity | **`code-minimalism`** |
| Name Fowler code smells in a Python tree | **`codebase-minimalism`** |
| Review PR/diff before merge (correctness, safety, YAGNI) | **`code-review`** |
| Look up version-sensitive library docs | **`tech-research`** |
| Safely sunset or migrate legacy APIs/systems | **`deprecation-migration`** |

---

## Installation & Setup

Skills install into `~/.agents/skills` because that is the root those hosts already scan, plus each host's native tree. Filtering with `--host codex`, `grok`, `opencode`, or `zed` also installs that portable root. Antigravity, Claude Code, and ZCode use their native roots. The product name is Precept. The install path stays `~/.agents/skills`.

### Host Discovery Paths

| Host | Rules file | Skill roots scanned (priority order) |
|---|---|---|
| portable | - | `~/.agents/skills` |
| project | `<project>/AGENTS.md` | `<project>/.agents/skills` |
| Codex | `~/.codex/AGENTS.md` | `~/.agents/skills`, `~/.codex/skills` (native mirror only) |
| Antigravity | `~/.gemini/GEMINI.md` | `~/.gemini/config/skills`, `~/.gemini/antigravity-cli/skills` |
| Claude Code | `~/.claude/CLAUDE.md` | `~/.claude/skills` |
| Grok | `~/.grok/AGENTS.md` | `~/.agents/skills` |
| Zed | `~/.config/zed/AGENTS.md` | `~/.agents/skills` |
| OpenCode | `~/.config/opencode/AGENTS.md` | `~/.agents/skills`, `<project>/.opencode/skills` |
| ZCode Desktop | `~/.zcode/AGENTS.md` | `~/.zcode/skills`, `~/.agents/skills`, `<repo>/.zcode/skills` |

### Automated Setup Script

```bash
chmod +x setup.sh
./setup.sh                    # Installs all 28 skills by default
./setup.sh --without-rust     # 27 of 28: skips rust-pro
./setup.sh --without-flutter  # 27 of 28: skips flutter-pro
./setup.sh --all              # 28 of 28: explicit full pack (same as default)
```

Useful flags:

```bash
./setup.sh --with-rust              # include Rust skill (default)
./setup.sh --without-rust           # skip Rust skill
./setup.sh --with-flutter           # include Flutter/Dart skill (default)
./setup.sh --without-flutter        # skip Flutter/Dart skill
./setup.sh --with-engram            # include engram-first skill (default)
./setup.sh --without-engram         # skip engram-first skill (for environments without eg)
./setup.sh --all                    # include both Rust and Flutter/Dart skills
./setup.sh --dry-run                # print destinations only
./setup.sh --host zed,codex         # subset of hosts; portable root is auto-included
./setup.sh --project                # current repo: .agents/skills + AGENTS.md
./setup.sh --link                   # symlink skills from this clone (dev)
./setup.sh --mirror-native          # also copy into native host skills dirs
./setup.sh --check-tools            # check status of recommended CLI tools (offline)
./setup.sh --install-tools          # install missing recommended CLI tools via Homebrew
./setup.sh --force                  # replace unmanaged same-name skill dirs and create undetected host dirs
```

To check or install recommended CLI tools (`rg`, `fd`, `sg`, `jq`, `yq`, `bat`, `delta`, `gh`, `tokei`, `shellcheck`, `gitleaks`, `duckdb`, `hyperfine`, plus `cargo-nextest` with `--with-rust`) independently:

```bash
./scripts/install-tools.sh --check
./scripts/install-tools.sh --install --with-rust
```

To inspect or reclaim expired untracked agent backup files (`> 24h`):

```bash
./scripts/clean-backups.sh          # dry-run in current workspace
./scripts/clean-backups.sh --yes      # delete expired untracked backups
```

Rules files are written atomically. If an existing file differs, the installer creates `AGENTS.md.bak.<timestamp>.<pid>` and preserves custom `##` sections. For OpenCode, `setup.sh` inspects `~/.config/opencode/opencode.json` (`mcp.engram` / `--compact`) to emit a managed `## OpenCode MCP Tool Mapping` section when `--with-engram` is active. Skill roots record installed names in `.precept-managed`. Pruning still reads the legacy `.agent-grimoire-managed` and `.agent-skills-managed` files, consolidates their entries into `.precept-managed`, and removes both old manifests. Pruning removes only managed skills.

Restart each agent session after install.

---

## Quality Assurance & Automated Tests

Run the test suite to verify YAML schemas and repository invariants:

```bash
# Run pytest schema and invariant checks
pytest tests/ -v

# Run setup and packaging behavior tests
bash tests/test_setup_script.sh
bash tests/test_package_script.sh

# Lint the Python scripts and tests
ruff check tests skills/*/scripts/*.py
```

---

## Offline Packaging (Air-gapped)

To package skills for transfer to an offline system:

```bash
chmod +x package.sh
./package.sh
./package.sh --skills-only          # only skills.tar.gz and skills.zip
./package.sh --bundle-only          # only precept.tar.gz and precept.zip
DIST_DIR=/tmp/out ./package.sh      # custom output directory
```

Packages are built from `git archive HEAD`, so untracked and ignored files (`.zcode/`, `docs/`, `.env*`, caches) are excluded. Builds go into a staging directory and replace the previous archives only after every requested artifact succeeds.

Packages generated in `dist/`:
- **`dist/skills.tar.gz` & `dist/skills.zip`**: Standalone skills package.
- **`dist/precept.tar.gz` & `dist/precept.zip`**: Complete offline bundle (`skills/`, `rules/`, `tests/`, `setup.sh`, `README.md`, `CHANGELOG.md`).
