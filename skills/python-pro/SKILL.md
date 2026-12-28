---
name: python-pro
description: >-
  Use when writing, changing, or deciding how to structure Python, even for a snippet or quick
  question: typing/pyright, asyncio/threads/processes, FastAPI/Django layout, uv, ruff. Not for
  minimal/zero-bloat stdlib-only rewrites (code-minimalism), runtime profiling (python-performance),
  pytest suites (python-testing), Polars/DuckDB (polars-duckdb), or PR review (code-review).
risk: safe
source: local
date_added: "2026-02-27"
---

# Modern Python Skill

Write clean, typed, idiomatic Python (3.12+ preferred). Covers module implementation, framework/layout architecture, and concurrency model selection.

- Load `references/concurrency-and-batch.md` when choosing `asyncio` vs `ThreadPoolExecutor` vs `ProcessPoolExecutor` or building resumable rate-limited pipelines.
- Load `references/architecture-and-patterns.md` when selecting frameworks (FastAPI/Django), designing `src/` layouts, assessing subsystems, or unifying workflows.
- Load `references/parser-generalization.md` when refactoring grammar, lexer, or normalization subsystems.
- Load `references/standalone-distribution.md` when packaging a wheel/sdist or auditing `pyproject.toml` dependencies.

## When to Use
- Writing, typing, or modernizing Python modules, CLIs, and APIs (`uv`, `ruff`, `pyright`, `pyproject.toml`)
- Choosing Python concurrency (`asyncio`, threads, processes) or framework/project layout
- Assessing an existing Python subsystem's boundaries or unifying workflows

## When Not to Use
- Profiling CPU/memory/I/O bottlenecks (`python-performance`)
- Writing or debugging `pytest` suites (`python-testing`)
- Tabular Polars/DuckDB/Arrow data wrangling (`polars-duckdb`)
- Setting up `.pre-commit-config.yaml` / `Makefile` hook pipelines (`precommit-initialization`)
- Reviewing diffs (`code-review`) or minimalist YAGNI rewrites (`code-minimalism`)

## Related Skills
- Use **precommit-initialization** to provision `.pre-commit-config.yaml`, `Makefile` targets, and Ruff/Bandit gates.
- Use **tech-research** (with Context7) when library/framework APIs are version-sensitive.
- Use **python-testing** to protect behavior with targeted `pytest -n 4` suites.
- Use **python-performance** to verify concurrency or layout changes with measurements.
- Before merge: **code-review**; on failure triage: **debugging-and-error-recovery**.

## 1. Version & Typing Standards
Confirm target Python version from `pyproject.toml` or `.python-version` first:
- **Python 3.12+ (Preferred)**: PEP 695 `type Alias = ...`, native generics `def first[T](items: list[T]) -> T:`, `@override`.
- **Python 3.10–3.11**: `X | Y` unions, builtin generics (`list[str]`), `typing_extensions` (`Self`, `Protocol`, `TypeGuard`).
- **Python <= 3.9**: Legacy maintenance only; keep changes minimal.

## 2. Core Engineering Principles
- **Model Boundary Separation**:
  - **Untrusted I/O Boundaries** (HTTP payloads, CLI args, external configs): Use Pydantic v2 (`model_validate`, `model_dump(mode="json")`, `by_alias=True`) or `pydantic-settings`. Distinguish confirmed empty config (`[]`) from unavailable config (`None` or error).
  - **Internal Domain Logic & Hot Loops**: Use `@dataclass(slots=True)` (or `frozen=True, slots=True`) for 5x–10x faster instantiation and 60% lower RAM.
- **Explicit Public Surface & Typing**:
  - Declare `__all__` in public modules; prefix internal helpers with `_`; include PEP 561 `py.typed` in typed packages.
  - Re-export `Final` constants with `from module import NAME` (never `NAME as NAME`, which Pyright flags as `Final` reassignment).
  - Prefer `typing.Protocol` (structural subtyping) over deep `abc.ABC` hierarchies.
- **Zero Import-Time Side Effects**: Never execute network I/O, DB connections, or heavy loads at import time.
- **Progress Visibility**: Add `tqdm` or flushed structured logs for loops/jobs > 5s (or > 100 iterations).
- **Standalone Packaging**: Never read checkout-relative `Path(__file__).parents[N]` paths at runtime; verify built wheels in a clean venv.

## 3. Recommended Tooling & Quality Thresholds
- **Environment & Packaging**: `uv` + `pyproject.toml` (`src/<pkg>/` layout for distributable libs; flat for small CLIs < 300 LOC).
- **Lint, Format & Types**: `ruff` (`C901` <= 10, `PLR0912` <= 12, `PLR0915` <= 50), `pyright` (or `mypy`).
- **Complexity & Duplication**: `complexipy` (<= 15 cognitive), `jscpd` (<= 3%), nesting <= 3 levels.
- **Tests**: `pytest -n 4` (`python-testing`).

## 4. Working Approach
1. Confirm Python version, runtime, and repository conventions.
2. Define module boundaries, `__all__`, and data contracts (`Pydantic` at boundaries, `@dataclass(slots=True)` internally).
3. Select concurrency (`references/concurrency-and-batch.md`) or layout (`references/architecture-and-patterns.md`) if applicable.
4. Implement with complete type annotations and complexity within caps (`CC <= 10`, `Cognitive <= 15`, `Nesting <= 3`).
5. Add targeted tests (`python-testing`) and run fast checks on modified files only: `ruff check <files>`, `pyright <files>`, `pytest -n 4 <test_file>`.

## Final Checklist
- [ ] Target Python version confirmed and modern syntax applied
- [ ] Pydantic v2 at I/O boundaries; `@dataclass(slots=True)` for internal models
- [ ] Public surface (`__all__`), `py.typed`, and zero import-time I/O verified
- [ ] Complexity (`CC <= 10`, `Cognitive <= 15`, `Nesting <= 3`) within caps
- [ ] Targeted `ruff`, `pyright`, and `pytest -n 4` checks passing on modified files
