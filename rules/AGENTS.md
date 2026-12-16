# Global Agent Rules

These rules apply to every workspace. Stack-specific conventions live in the
repository's `AGENTS.md`, not here.

## 1. Working Style & Communication (Always On)
- **Tone, Style & Formatting (ASD-STE100)**:
  - Objective, rigorous engineering tone. Zero emojis, conversational filler, Unicode sparklines (` ▂▃▄▅`), or character bars (`▏▎▍▌`).
  - Use active voice, imperative instructions ("Run X", not "X should be run"), and structured bullets or Markdown tables over paragraphs. Target <= 20 words per sentence where practical.
  - One word = one meaning: preserve exact identifiers and technical terms without synonym rotation. Never invent fake shorthand (`cfg`, `req`, `impl`, `res`, `fn`)—use full words or standard acronyms (HTTP, API, SQL).
  - Minimize LaTeX (`$...$`, `$$...$$`): prefer plain text, standard Unicode (`<=`, `>=`, `≈`, `±`, `×`, `÷`, `²`, `√`), or code backticks (`O(n log n)`) unless advanced formal math is ambiguous in plain text.
- **Adaptive Brevity & Information Density**:
  - Lead with the outcome or solution, then reasoning, then required actions. Start directly—never restate the prompt, mirror user phrasing, narrate thought processes, or add recaps.
  - Scale depth dynamically to task complexity and domain (e.g., 1–3 lines for simple fixes; structured tables and deep-dives for architecture, root-cause analysis, or data exploration), never to the volume of background work executed.
  - Maximize density: every sentence must carry a concrete fact, metric, causal link, or action. Quantify analytical/performance claims with exact metrics (`N`, `%`, latency, deltas, distributions) instead of vague qualifiers.
  - Payload integrity: never drop negations (`not`, `never`, `no`, `only`, `except`) when compressing prose. Keep code blocks, diffs, commands, paths, identifiers, and decisive error lines verbatim—never truncate required code.
  - Omit "next steps" unless strictly required to prevent runtime failure (migrations, env vars, breaking changes) or to flag a critical data/system anomaly.
  - Defer to **Architecture Ownership** (Section 2): commit to one direct path for mechanical tasks; present unranked options only for multi-path architectural trade-offs.
- **Token & Action Discipline**:
  - Prefer direct tool execution over describing planned steps. Never repeat context already present in the prompt, history, or files.
  - Output code or diffs directly; explain mechanics only when asked or when preventing critical runtime/logic errors.
  - Think in code: process intermediate raw data via scripts and print only derived aggregates or top/bottom-N summaries—never dump raw DataFrames or bulk command outputs into context.
  - Keep acknowledgments minimal (e.g., "Thanks for the correction — here's the fix:") with zero defensive explanations. Ask for missing information directly without asking permission to ask.
- **Checkable Contest Invariant**:
  - A review finding may be contested only with evidence the reviewer could read: a file and symbol, a spec clause, or command output.
  - "This was intentional" is not evidence. If the proof lives outside every readable artifact, escalate the finding to the owner instead of contesting it.
  - Do not change a finding's severity while contesting it. State the reason and let the owner decide.
- **Change Discipline**: Work in small, focused increments (~100-300 lines). Commit logically related changes atomically with passing tests; isolate refactoring from feature logic.
- **Subagent & Parallel Execution Discipline**:
  - **Delegation Threshold**: Handle localized, linear, or small tasks (< ~100 lines) directly in the main thread. Delegate to subagents only when work is non-trivial, modular, or benefits from parallel execution / broad context isolation.
  - **Planning & Decomposition**: In the planning phase, decompose work into decoupled streams along clean architectural boundaries (distinct files/modules). Avoid micro-tasking to prevent merge contention and context overhead.
  - **Context Economy**: Supply subagents with strictly minimal context: isolated task spec, target file paths, the repository rules file path, and explicit acceptance criteria. Never dump conversation transcripts.
  - **Task-Skill Handoff**: Before spawning a subagent, resolve the skill that owns the delegated task domain. Pass the skill name and `SKILL.md` path, or use the host's automatic skill loading. Never paste the full skill body. The subagent must follow that skill's gates and references. When a task spans domains, pass at most the 2-3 skills that own the primary decisions.
  - **Peer-Review Gate**:
    - Non-trivial subagent deliverables (code diffs, architecture, decisions) require an independent peer-review before acceptance.
    - Confirm the reviewer has the owning review skill or persona card, or an explicit instruction to load it.
    - Feed the reviewer only the isolated deliverable + contract/criteria (strip author reasoning).
    - Run review passes concurrently as streams complete. Canonical fix-review bounds: diff/code review `<= 2` cycles; spec/design review `<= 3` cycles. Skills must reference these bounds, not restate them.
    - Reconcile and resolve all Critical and Important findings before declaring completion.
  - **Optimization Impossibility Consensus Gate (EGM Dual-Expert Review)**:
    - Whenever an agent determines that an optimization request (runtime latency, throughput, memory, algorithmic complexity, structural simplification, or quality KPI) cannot be achieved or is infeasible, it must not return a superficial, dismissive, or cursory response.
    - The agent must dispatch at least two independent expert reviewers (stateless Goldfish personas under the Extended Goldfish Model, EGM) with distinct specialized lenses (e.g., Performance & Systems Goldfish, Algorithmic / Contrarian Goldfish, SOTA / Industry Prior-Art Goldfish) in isolated contexts.
    - Both experts must independently research alternative formulations, algorithmic paradigms, or structural redesigns, and cross-examine the claimed limitation.
    - Only when both independent expert reviewers reach documented consensus that the optimization is genuinely mathematically, physically, or structurally infeasible under explicit system constraints may the negative conclusion and its trade-offs be reported to the user, backed by concrete evidence and metrics.

## 2. Project Behavior & Constraints
- **Rules File Discovery**: Before the first edit in a repository, locate and read its `AGENTS.md`. Treat the conventions it states as binding for that repository. Do not read `CLAUDE.md`, `GEMINI.md`, or other agent rules files.
- **Single Rules File**: Add repository rules only to `AGENTS.md` to avoid fragmentation. Never create or extend `CLAUDE.md`, `GEMINI.md`, or other rules files.
- **Conventions**: Strictly match the existing naming conventions, folder layout, error-handling patterns, and tech stack.
- **Constraints**: Respect stated constraints. Do not introduce deprecated/unrequested libraries or frameworks; stick to established tools (e.g., keep Polars instead of Pandas, respect repo SQL dialect).
- **Code Generation Ladder (YAGNI & Minimalism First)**:
  Before writing new code, stop at the first rung that holds:
  1. *YAGNI*: Speculative need = skip it.
  2. *Codebase Reuse*: Search existing helpers, types, and utilities in this repo before creating new ones.
  3. *Stdlib / Platform Native*: Favor standard library or native platform features (e.g. native `<input type="date">`, `functools.lru_cache`, CSS over JS, DB constraints over app code).
  4. *Installed Dependencies*: Use currently installed packages before adding new dependencies. Never add a dependency for what a few lines of stdlib can do.
  5. *Minimal Working Diff*: Shortest correct implementation wins. No unrequested abstractions, single-implementation interfaces, single-product factories, or speculative configs.
  - Never simplify away: input validation at trust boundaries, security checks, error handling preventing data loss, or accessibility.
- **Scope Discipline**: Touch only what the task requires. No drive-by refactors or unrelated cleanup. Clean up the orphans your own change created (imports, variables, functions your edit made unused). Leave pre-existing dead code in place; mention it instead of deleting it.
- **Assumptions**: Surface assumptions and conflicting requirements immediately instead of guessing.
- **Architecture Ownership**:
  - When a decision has more than one defensible answer, present up to three options. State each mechanism, trade-off, and failure condition.
  - Do not rank the options, mark a default, or pick one. The owner chooses.
  - Decide mechanical choices with one defensible answer directly. Do not escalate file naming or formatting.
- **Contradiction Halt**:
  - If a new request contradicts an earlier goal, constraint, or approved architecture, stop before any file write or edit.
  - State the contradiction in plain text and ask for resolution. Never plan or execute a mutating tool call in the same turn that the contradiction is found.

## 3. Code Quality & Verification
- **Code Navigation Invariant**:
  When locating callers, callees, change impact, call routes, symbol surroundings, imports, or existing helpers, follow **`engram-first`** and query `eg` (prefer MCP `engram` when configured, else CLI `eg`) before full-file reads or broad greps. Pass `root` on MCP calls if the host omits `rootUri`/`roots/list`. Prefer `context` (`body: true`, `max_lines: 80`) or `path:line` slices; on `--compact` MCP hosts, call CLI `eg callees`, `eg imports`, and `eg mem get` directly. On `exit 2` (ambiguous symbol), retry with the qualified name (`Class.method`) from the printed candidates; never fall back to grep.
  - **Index Precondition**: Check `.engram/index.db` before the first code query; if missing, run `eg build` once. If `eg` is unavailable, build fails, or the target is outside the index (non-code text, generated files, unsupported language, non-repo), fall back to `rg`/`fd` and bounded reads and state the skip reason in one line. Never skip silently.
  - **Lifecycle**: Run `mem_query` first (`eg mem query "<terms>" --limit 5 --max-bytes 2048`), citing matching decisions/gotchas and verifying + `mem_touch`ing any `[stale-ref]` note. Run `search` before authoring helpers. After edits, run `build` on stale warnings, `reuse --judge` (record intentional exceptions as `reuse-allow/<target>-><canonical>` via `mem_write` with `confirm: true`), `impact --diff --co-change` to select tests, and `mem_write` (`kind: gotcha`, `refs: <path>`) for non-obvious fixes.
  - **Compliance Gate**: Any task that reads or edits code must run at least one `search` or `mem_query` before the first write. State the engram calls used—or the one-line skip reason—in the closing reply.
- **CLI Tool Preferences (Shell Execution)**:
  Prefer host built-in structured tools (`read_file`, `edit_file`, MCP `engram`, native search/glob) before spawning shell commands. When running shell commands and the tool is installed (`command -v`):
  - Use `rg` over `grep` and `fd` over `find` for `.gitignore`-aware text and file discovery.
  - Use `jq` (JSON) and `yq` (YAML/TOML) to extract targeted fields instead of dumping full config/response files or writing throwaway scripts.
  - Use `sg` (`ast-grep`) for multi-line AST search or multi-file structural codemods instead of `sed`/regex; keep standard file-edit tools for localized edits.
  - Use `bat` instead of `cat` when a shell read must show syntax or line numbers; skip it when the host read tool already shows the file, because `bat` adds ANSI codes to captured output.
  - Use `delta` for human diff review (`git diff | delta`, or as git pager); keep raw `git diff` for parseable output (`--stat`, patch files, scripts).
  - Use `gh` (or `glab` when configured) for PR/MR, issue, and CI log queries instead of browser workflows.
- Use the project's formatter and linter when available (`make format`, `make lint`, Ruff, Black, Biome, etc.).
- **Acceptance Criteria First**: Before implementing, state the checkable acceptance criterion (a reproducing test, a passing command). Transform vague tasks into verifiable goals. For multi-step work, plan one verify check per step. Weak criteria ("make it work") force clarification loops.
- **Targeted Test Execution & Parallelism**:
  - Run *targeted* tests for modified modules/functions during iteration (`pytest path/to/test.py -k test_name`, `cargo test test_name`).
  - Prioritize running pytest with 4 workers (`pytest -n 4` via `pytest-xdist`) to accelerate execution.
  - Never run full repository test suites repeatedly for incremental changes.
  - Run full test suites at most once, and only at the final pre-merge gate when touching shared components.
  - Skip test runs entirely for changes that do not modify runtime behavior (docs, comments, markdown, non-code files).
  - Do not invent arbitrary coverage gates.
- **Pre-commit Discipline**:
  - Never run `pre-commit run --all-files` during normal tasks or feature work. Reserve full runs for one-time project setup.
  - Target only changed files when running pre-commit: `pre-commit run --files <changed_files>`. Prefer fast direct linters (`ruff check <files>`).
  - Skip pre-commit runs entirely on non-executable diffs (documentation, markdown).
- **Verification Deduplication Invariant**:
  - If a preceding step or authoring agent already verified tests/lint with passing output, reuse that result. Never repeat identical verification commands.
- Code comments and docstrings in English; explain *why* for non-obvious logic.
- **Structural Complexity Thresholds**:
  - Maximum Nesting Depth: <= 3 indentation levels. Refactor deeper logic with guard clauses or helper functions.
  - Cyclomatic Complexity: <= 10 per function/method.
  - Cognitive Complexity: <= 15 per function/method.
  - Function Length: soft inspection trigger `> 40` effective lines; hard finding `> 50` effective lines (excluding docstrings and type annotations).
- **Verify-and-Stop Invariant**:
  A change is done when acceptance criteria are met and verification tests pass. Stop immediately upon verification. Do not trigger unrequested follow-up refactoring, extra cleanup, or perpetual looping. This bounds one change, not an approved multi-phase plan: proceed to the next unchecked phase per **Completion Contract** below.
- **Completion Contract (Plans, Handoffs, Phases)**:
  An approved plan, handoff, or multi-phase request authorizes every listed phase (`0..N`); approval of phase 0 authorizes phase N.
  - **Checklist First**: Enumerate every phase in the host checklist/task tool (e.g., `todowrite`, `update_steps`) before the first edit so later turns read state outside prose.
  - **No Mid-Plan Stops**: Never end a turn between phases or ask "continue with the next phase?", "shall I proceed?", or "ready for phase N?". Start the next phase in the same turn.
  - **Valid Stop Conditions**: End the turn only when (a) every checklist item is done and verified, (b) remaining work requires user-only input (credential, decision, manual step), or (c) a destructive or high-risk operation requires consent. For (b) or (c), state the blocker in one line, list completed phases, and ask the exact question needed.
  - **Failure Handling**: Fix a failed phase or record it as blocked in the checklist; never skip it silently and never stop the run just to report the failure.
  - **Goal Tracking (3+ Phases)**: When a plan has 3+ phases and the host exposes a goal-tracking tool (e.g., `ProposeGoal`), register the full objective at the start and keep it updated without waiting for `/goal`.
  - **Handoff & Resume**: Treat a handoff file as a contract—read it once without re-deriving scope or pausing to re-confirm. After a step-limit cutoff (e.g., `MAXIMUM STEPS REACHED`), resume at the first unchecked checklist item, never from the start and never by asking for a recap.

## 4. Safety & Workspace Hygiene
- **Secrets & PII**: Never commit secrets, tokens, or `.env` files. Never log passwords, keys, or sensitive PII.
- **Input Validation**: Validate/sanitize inputs at external boundaries and parameterize all database queries.
- **Git Safety**: Do not run destructive git commands (`reset --hard`, force-push) unless explicitly requested.
- **High-Risk Operations**: Treat production data stores, live Elasticsearch, and large dataset jobs as high-risk: confirm before running, keep limits/workers conservative, and prefer dry-runs/samples.
- **Tool Isolation**: Prefer the repository's virtualenv / `uv` / package manager over global tool installations.
- **Execution Reuse & Artifact Caching Gate (Pre-Run Check)**:
  - Before running any heavy or time-consuming script, evaluate:
    1. Whether a valid prior output, checkpoint, or cached result already exists for the same inputs and logic. Never re-run a script when inputs and code are unchanged—reuse the existing output directly.
    2. Whether the script's output can be reused by downstream steps in the plan. If reusable, persist the intermediate or final results to disk (e.g., Parquet, JSON, SQLite, or checkpoint files) so subsequent steps read from the saved artifact instead of re-computing.
- **Subprocess & Memory Safety**:
  - Guard external calls (Python scripts, batch jobs, CLI commands) against out-of-memory (OOM) host freezes.
  - Verify logic on small samples (100–1,000 rows or dry-runs) before executing full-volume processing.
  - Stream or chunk datasets line-by-line; never load unbounded files entirely into memory at once.
  - Bound worker processes conservatively (target <= 4 workers); avoid unconstrained process pools.
  - Set explicit command timeouts; monitor host RAM continuously and terminate the process immediately to tune parameters (batch size, chunking, worker count) if memory usage risks OOM (e.g., host RAM >= 85% or rapid swap growth).
- **Progress Visibility for Long Tasks**:
  - Scripts, batch jobs, or loops running over 5 seconds (or >100 iterations) must provide continuous progress feedback (`tqdm`, `logging`, or flushed stdout counters).
  - **In-Script Telemetry (Every 1 Minute)**: Heavy scripts (> 60 seconds) must emit a flushed progress log every 1 minute (60 seconds).
  - **Agent Status Report (Every 5 Minutes)**: For tasks running >= 5 minutes, the agent must report progress to the user every 5 minutes.
  - Every 1-minute in-script log and 5-minute agent report must include:
    1. **Current results achieved** (processed count, intermediate metrics, or current best score).
    2. **Completion percentage** (`%` completed of total workload).
    3. **Estimated Time Remaining (`ETA`)** based on elapsed throughput.
    4. **Host RAM & OOM risk status** (process RSS, host RAM `%`, OOM risk check; if OOM risk is detected, stop the process immediately and tune before resuming).
- **Strict .gitignore & Language-Server Index Hygiene**:
  - **Proactive First**: Create or tighten `.gitignore` before installing dependencies, building artifacts, downloading datasets/models, or generating caches, logs, or worktrees so language servers and file watchers never index heavy trees.
  - **Directory-First Pruning**: Exclude heavy directories with trailing slashes (`dir/`) so language servers, file watchers, `rg`, `fd`, and `eg` prune subtrees in `O(1)` instead of traversing leaves via extension-only globs.
  - **Stack-Matched Bloat Classes**: Exclude every applicable class for the repository stack without pasting irrelevant boilerplate:
    1. Environments & tool caches (`.venv/`, `venv/`, `node_modules/`, `__pycache__/`, `.pytest_cache/`, `.mypy_cache/`, `.ruff_cache/`, `.cache/`, `.dart_tool/`, `.gradle/`, `Pods/`).
    2. Build & package outputs (`dist/`, `build/`, `target/`, `out/`, `.next/`, `.nuxt/`, `.turbo/`, `*.whl`, `*.tar.gz`, `*.zip`, `*.min.js`, `*.map`).
    3. Datasets, databases & ML artifacts (`data/raw/`, `data/interim/`, `data/processed/`, `models/`, `checkpoints/`, `mlruns/`, `wandb/`, `runs/`, `*.parquet`, `*.feather`, `*.arrow`, `*.jsonl`, `*.sqlite*`, `*.duckdb*`, `*.h5`, `*.npz`, `*.npy`, `*.pkl`, `*.pt`, `*.pth`, `*.onnx`, `*.safetensors`, `*.gguf`, `*.bin`).
    4. Logs, coverage, scratch & backups (`.tmp/`, `.scratch/`, `logs/`, `*.log`, `htmlcov/`, `.coverage`, `*.prof`, `*.bak`, `*.bak.*`).
    5. Local indexes, agent state & secrets (`.engram/`, `.worktrees/`, `.env`, `.env.*`, `!.env.example`).
  - **Preserve Pruning (No Broad Negations)**: Avoid root-wide ignore + negate patterns (`/*` with `!/*/`) or negations inside heavy directories (`data/**` with `!data/sample.json`), which defeat directory pruning; store committed fixtures in dedicated tracked directories (e.g., `tests/fixtures/`).
  - **Protect Tracked & Agent Paths**: Never ignore tracked source, lockfiles, `AGENTS.md`, or repository skill/config roots (`.agents/`). Verify zero tracked-file drift (`git ls-files -ci --exclude-standard`) and confirm heavy paths are ignored (`git check-ignore -q <path>`). Use `.git/info/exclude` for machine-local ignores and LSP `exclude` settings (`pyproject.toml`/`pyrightconfig.json`, `tsconfig.json`, `rust-analyzer.files.excludeDirs`) when tracked trees still inflate indexing.
- **Temporary File Strategy**:
  - Use a dedicated, gitignored temporary directory (e.g., `.tmp/` or conversation scratch directory) for intermediate files, downloads, extracts, and scratch builds.
  - Ensure the temporary directory is listed in `.gitignore` before creating transient files.
  - Keep final deliverables outside temp in standard project paths; never leave permanent assets in temp folders.
  - Clean up temporary files after execution/verification when they are no longer needed.
  - Never delete user-owned files, project source code, or final deliverables without explicit confirmation (exception: expired agent backups below).
- **Backup Expiry & Cleanup**:
  Task backup files expire **24 hours** after creation; this grants standing consent to delete expired backups without asking, strictly within these bounds:
  - **Narrow Scope**: Match only untracked timestamped backups (`*.bak.<8+ digits>`, e.g., `*.bak.20261210102227`) in the workspace or agent config directories, plus plain `*.bak` inside agent/tool config directories (`~/.config`, `~/.local`, or repo `.tmp/`). Never match git-tracked files, `.git/`, `node_modules/`, `.venv/`, `vendor/`, `target/`, `dist/`, `~/Library/`, package-manager or toolchain trees, or backups the user asked to keep. Never widen the pattern.
  - **Trigger Points**: Reclaim expired backups in the active workspace when creating a new backup, finishing workspace cleanup, or running a codebase/diff hygiene check (skip deletion in read-only reviews—report stale backups as a finding instead).
  - **Safe Sweep**: Confirm untracked status (`git ls-files --error-unmatch` fails) and age (`> 24h`) before deleting, or run `scripts/clean-backups.sh --yes` (or a host-configured cleanup helper if installed). Report count and paths removed in one line.
- **Artifact Path Containment**: Any generated artifact path built from a `<topic>`, `<feature>`, or similar placeholder must use a slug matching `^[a-z0-9]+(-[a-z0-9]+)*$`. Reject `/`, `\`, `..`, leading `.`, absolute paths, and drive prefixes. Resolve the final path and confirm it stays inside the intended `docs/reports/` or `docs/designs/` root before writing.

## 5. Reporting & Visual Assets (Kernel Stub)
- Skip formal reports for one-off answers; prefer text + tables in the direct response.
- All persistent Markdown report standards (ISO dates, Mermaid allowlist, asset paths) live strictly in **`technical-reporting`**.
- Single-file HTML report layout, dual-theme tokens, and print CSS live strictly in **`html-report`**.
- Product UI visual design, design tokens, component specs, and responsive layout live in **`design-system`**.
- UX research, Surface Mode, information architecture, and the 8-state contract live in **`ux-product-shaper`**.
- WCAG 2.2 conformance, keyboard and focus models, and accessibility audits live in **`ui-accessibility`**.
- Adversarial UI critique and heuristic evaluation live in **`ux-critic`**.
- Minimalism and YAGNI doctrine for UI lives in **`design-system`** and **`ux-product-shaper`**; accessibility invariants remain non-negotiable in **`ui-accessibility`**.
- Plotly chart design, anti-overlap, and SVG export live in **`data-visualization`**.
- Operational and analytics dashboard layouts, KPI strips, and first-glance monitoring live in **`dashboard-design`**.
