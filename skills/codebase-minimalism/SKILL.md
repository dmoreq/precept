---
name: codebase-minimalism
description: >-
  Audit a codebase (read-only) to produce an excess-LOC or Fowler code-smell
  refactor plan with cut_loc estimates for duplicate concepts, shadow flags,
  DTO clones, reinvented helpers, or structural smells. Not for bug/security
  PR reviews (code-review), editing/writing minimal code (code-minimalism), or
  README contract drift (codebase-contracts).
risk: safe
source: local
date_added: "2026-11-06"
---

# Codebase Minimalism & Smell Audit

Produce an owner-approved refactor plan that quantifies excess LOC (`cut_loc`) across duplicate concepts, shadow flags, DTO clones, reinvented helpers, and Fowler structural smells. **Read-only: never edit scanned code.**

- Load `references/semantic-duplication-matrix.md` when classifying cross-module duplication alerts.
- Load `references/refactor-blueprint.md` when building the canonical replacement table.
- Load `references/fowler-catalog.md` for the 21 Fowler smell types, manual rows, and owning refactor skill.

## When to Use
- User asks to slim, debloat, reduce LOC, cut excess lines, or audit a repo for duplicate/excess code
- Suspected structural smells across a package needing a Fowler smell table + `cut_loc` plan
- Reinvented helpers, shadow boolean flags, DTO clones (`UserData`/`UserDTO`), or SDK client bypasses across modules

## When Not to Use
- Writing or simplifying local code directly (`code-minimalism`)
- Diff correctness, security, or test-gap PR reviews (`code-review`)
- Sunsetting a published API, shim, or facade (`deprecation-migration`)
- Directory README or spec drift (`codebase-contracts`)

## Workflow

### 1. Harvest & Scan (No Full-File Sequential Reads)
Run one or both bundled scripts depending on scope, keeping all outputs inside `--out-dir`:
```bash
# Cross-module duplication & excess LOC harvest
python3 skills/codebase-minimalism/scripts/universal_extractor.py <root> \
  --out-dir .tmp/codebase-minimalism

# Python Fowler smell scan (13 automated rows)
python3 skills/codebase-minimalism/scripts/smell_scan.py <root> \
  --out-dir .tmp/codebase-minimalism
```
Read `.tmp/codebase-minimalism/universal_summary.md` and/or `.tmp/codebase-minimalism/smell_summary.md` only (`--full-symbols` only when needed). Use `tokei <root>` for fast LOC baselines and `sg` (`ast-grep`) to verify multi-line structural clones.

### 2. Cluster & Manual Rows
- **Duplication path**: Partition alerts into bounded contexts and confirm each HIGH/MEDIUM alert in source.
- **Smell path**: Fill the 8 manual rows in `references/fowler-catalog.md` (run `git log` for Divergent Change / Shotgun Surgery only if permitted; else mark `insufficient data`).

### 3. Critique (Three Lenses, One Pass)
Keep in-thread under ~100 lines (`rules/AGENTS.md` §1); spawn subagents only above that threshold:
1. Canonical type/Enum vs shadow flags and DTO clones.
2. Duplicate helpers vs stdlib or existing shared modules (`eg search` / `eg reuse`).
3. Accuracy and side effects (defer unmeasured latency claims to `python-performance`).

### 4. Blueprint & KPI
Write the refactor table (`references/refactor-blueprint.md`) with `benefit` and `cut_loc` (lines deleted minus lines added; never invent `cut_loc`). Mark `blocked` for public signatures, unproven dead code, webhooks, or `getattr` targets (hand off to `deprecation-migration`; exclude from KPI).
- **Duplication KPI**: `Excess LOC found: N` (sum of `cut_loc` on proposed rows).
- **Smell KPI**: `Smells found: N` | `Smells in plan: N` | `Effectiveness: in plan / found`.
Stop after writing the plan.

## Gotchas
- Greedy DRY: identical lines in distinct bounded contexts with different reasons to change stay separate.
- `smell_scan.py` and dead-code candidates are Python-only; non-Python harvest is regex-approximate—verify in source before collapsing.
- Enum replacements must preserve external default values.

## Related Skills
- Use **engram-first** (`eg reuse`, `eg impact`, `eg callers`) for fast static index queries.
- Use **code-minimalism** to execute approved local simplification or YAGNI rewrites.
- Use **deprecation-migration** when removing public symbols, shims, or dead code.
- Use **python-testing** to lock inputs/outputs before editing; **debugging-and-error-recovery** for final verification discipline.

## Final Checklist
- [ ] Extractor/scanner ran; summary read inside `.tmp/codebase-minimalism/`
- [ ] Alerts/smells confirmed in source (manual rows filled or marked `insufficient data`)
- [ ] Plan lists `benefit` and `cut_loc` per proposed row; blocked rows separated
- [ ] Reported KPI matches mode (`Excess LOC found` or `Smells found / in plan`)
- [ ] Zero scanned source files edited
