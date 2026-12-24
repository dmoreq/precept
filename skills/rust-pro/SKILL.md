---
name: rust-pro
description: >-
  Implement production Rust (Edition 2024, rustc 1.85+), Tokio async concurrency
  (channels, JoinSet, CancellationToken, backpressure), and PyO3/Maturin native
  Python extensions. Not for pure Python (python-pro), Flutter/Dart (flutter-pro),
  or PR reviews (code-review).
risk: safe
source: local
date_added: "2026-09-11"
---

# Production Rust, Async Tokio & PyO3 Skill

Senior Rust for services, crates, CLIs, Tokio async pipelines, and PyO3/Maturin extensions. Edition 2024 requires **rustc 1.85+** (stay on Edition 2021 if MSRV < 1.85).

- Load `references/async-tokio.md` for Tokio structured concurrency (`JoinSet`, `CancellationToken`), channels (`mpsc`, `oneshot`, `broadcast`, `watch`), `select!`, streams, and backpressure.
- Load `references/pyo3-maturin.md` when exposing a profiled CPU-bound hotspot to Python via PyO3 (`Bound<'py, T>`, `detach`, `maturin`).

## When to Use
- Building or refactoring Rust services, libraries, CLIs, or async Tokio pipelines
- Ownership, lifetime, borrowing, trait design, error handling, or `unsafe` invariants
- Exposing a profiled CPU-bound Rust extension to Python via PyO3 + Maturin

## When Not to Use
- Pure Python modules (`python-pro`) or Flutter/Dart (`flutter-pro`)
- Unprofiled Python-to-Rust rewrites (`python-performance` first)
- PR diff audits (`code-review`)

## Related Skills
- Use **python-performance** first to confirm a CPU-bound hotspot before building a PyO3 extension.
- Use **precommit-initialization** to configure `cargo fmt`, `clippy`, and `cargo test --locked` gates.
- Before merge: **code-review**; on failure triage: **debugging-and-error-recovery**.

## Core Principles & Stack
- **Errors**: `thiserror` (libraries) + `anyhow` (applications); `Result` + `?`; zero `.unwrap()` / `.expect()` in non-test code.
- **Types & Dispatch**: Static dispatch first (`dyn` only when required); newtypes, `Cow`, `PhantomData`; native async trait methods on 1.85+.
- **Async (Tokio)**: Structured concurrency (`JoinSet`, `CancellationToken`), bounded channels, never hold locks across `.await`, offload blocking work via `spawn_blocking` (`references/async-tokio.md`).
- **Safety**: Minimize `unsafe`; every `unsafe` block has a `// SAFETY:` comment; validate with Miri.
- **Observability & Quality**: `tracing` over `println!`; `clippy` with `clippy::cognitive_complexity` turned on (off by default), and `cognitive-complexity-threshold = 15` and `excessive-nesting-threshold = 3` in `clippy.toml`; target tests via `cargo test <name>` or `cargo nextest run <filter>`.

## Checklist
- [ ] MSRV / edition confirmed (2024 => 1.85+) and error strategy (`thiserror` vs `anyhow`) chosen
- [ ] Zero `.unwrap()` / `.expect()` in non-test paths; all `unsafe` blocks carry `// SAFETY:`
- [ ] Async tasks tracked (`JoinSet`), bounded backpressure, zero locks across `.await`
- [ ] PyO3 extensions release the GIL (`Python::detach`, `allow_threads` before PyO3 0.26) for CPU compute and pass `pytest` parity
- [ ] `cargo clippy` clean (Cognitive <= 15, Nesting <= 3) and targeted `cargo test` passes
