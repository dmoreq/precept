---
name: code-minimalism
description: >-
  Write the simplest, shortest code (YAGNI, stdlib first) or simplify working
  code without changing behavior (flatten nesting, remove bloat). Use for
  /minimal, /ponytail, "simplest solution", "be lazy", "zero bloat", or
  refactoring messy functions. Not for repo-wide duplicate/smell refactor plans
  (codebase-minimalism), PR bug/security audits (code-review), or module setup
  (python-pro).
risk: safe
source: local
date_added: "2026-09-22"
---

# Code Minimalism & Simplification Skill

Channels a pragmatic senior engineer: the best code is the code never written, and existing working code should be clear without changing behavior. Reach for the standard library before custom code, native platform features before dependencies, and one clear line before fifty.

- Load `references/generalization-and-export-audits.md` when auditing a module for ad-hoc dialect copies, regex/lexer duplication, or vocabulary/export consolidation.
- Load `references/gitignore-optimization.md` when pruning or auditing `.gitignore` and exclusion rules.

## When to Use
- Writing the "simplest solution", "minimal code", "be lazy", "zero bloat", or "yagni"
- Explicit slash commands: `/minimal`, `/ponytail [lite|full|ultra]`
- Simplifying working code that is harder to read, maintain, or extend (nesting, naming, accidental complexity)
- Refactoring speculative abstractions, boilerplate, or unnecessary dependencies down to bare essentials

## When Not to Use
- Non-coding requests (prose, translation, stakeholder narratives)
- Repo-wide excess-LOC or Fowler smell refactor plans without editing code (`codebase-minimalism`)
- Diff correctness, security, or test-gap PR reviews (`code-review`)
- Sunsetting a published API or multi-system migration (`deprecation-migration`)
- Performance-critical rewrites requiring profiling (`python-performance`)

## Related Skills
- Use **engram-first** (`eg search`) to reuse canonical existing helpers before authoring new code.
- Use **python-pro** for typed module/package setup, concurrency, or architecture layout.
- Use **codebase-minimalism** for slim, debloat, reduce LOC, or repo-wide smell/duplication refactor plans.
- Use **code-review** to inspect diffs for bugs, security, and complexity budgets.
- Use **python-testing** to lock behavior before simplifying risky code; use **debugging-and-error-recovery** for failure triage and final check termination.

## 1. Anti-Bloat Heuristics & Ladder
Follow the Code Generation Ladder in `rules/AGENTS.md` §2 (YAGNI -> Codebase Reuse -> Stdlib/Platform -> Installed Deps -> Minimal Working Diff):

| Pattern | Bloat Anti-Pattern | Minimal Replacement |
| :--- | :--- | :--- |
| **Data modeling** | ABC + 1 concrete class | Single standard class or `@dataclass(slots=True)` |
| **Configuration** | Dynamic JSON/YAML loader for 3 static flags | Module-level constant dict or dataclass |
| **Control flow** | Strategy pattern with registry for 2 branches | Plain `if/else` or `match` statement |
| **Dependencies** | External package for simple task | Stdlib (`pathlib`, `itertools`, `functools`) |
| **Validation** | Custom metaclass validator | Direct guard or schema at trust boundary |

**Equal-size tiebreak**: between two options of equal size, take the one correct on edge cases.

## 2. Behavior-Preserving Simplification Recipes
When simplifying existing working code (one change at a time, keeping tests green):
1. **Invert & Guard**: Invert nested conditional branches to return/continue early (`Nesting <= 3`).
2. **Dispatch Table / Dict Map**: Replace long `if/elif/else` ladders with dictionary or `match` lookups.
3. **Pipeline & Decomposition**: Follow `rules/AGENTS.md` §3 for canonical complexity limits; extract multi-step sequences into private helpers within the hard length threshold in `rules/AGENTS.md` §3.
4. **Preserve Exact Semantics**: Never change outputs, errors, side effects, or regex flags/keywords while merging branches; pass caller flags into a shared classifier instead of merging distinct contexts; walk `ast.Call` (`re.compile` / `regex.compile`) rather than grepping strings to prove SSOT compile rules.
5. **Preview Multi-File Edits**: Use `sg` (`ast-grep`) before applying repetitive structural rewrites across files.

## 3. Generalization & Bloat Audit Principles
When auditing a module (`references/generalization-and-export-audits.md`):
1. Verify live execution paths from production entry points before calling a class "dead".
2. Separate general mechanisms from domain heuristics; do not equate moving hardcoded rules into JSON with generalization.
3. Lock public outputs before collapsing duplicate branches or deleting shims; keep commit slices import- and typecheck-clean.

## 4. Intensity Levels, Trust Boundaries & Ceiling Markers
| Level | Behavior |
| :--- | :--- |
| **lite** | Build what was requested; note the simpler stdlib alternative in one sentence. |
| **full** (default) | Enforce YAGNI ladder and stdlib/platform-native first; shortest working diff. |
| **ultra** | Deletion before addition; challenge unnecessary abstractions immediately. |

- **Non-Negotiables**: Never simplify away trust boundaries, security checks, accessibility, or data-loss error handling (`rules/AGENTS.md` §2).
- **Root Cause vs. Band-Aid**: Grep callers before editing; fix once at the root cause.
- **Ceiling Markers**: Document known scaling bounds inline:
  ```python
  # ponytail: linear scan over <=500 rules; switch to Aho-Corasick trie if rule count exceeds 5,000
  ```
- **Anti-Weeds (Design Plans)**: Flag helper pseudocode in high-level designs; an abstraction with one caller is a weed.

## Final Checklist
- [ ] Stopped at highest applicable rung of `rules/AGENTS.md` §2 Code Generation Ladder
- [ ] Behavior preserved exactly (inputs, outputs, exceptions, trust boundaries untouched)
- [ ] Zero single-implementation interfaces, speculative configs, or unrequested dependencies
- [ ] Deliberate shortcuts annotated with `# ponytail:` ceiling markers; one targeted test/check verified
- [ ] Reply ends with one line: what was skipped or not checked, and the risk the user must know
