---
name: flutter-pro
description: >-
  Use when writing, fixing, or asking how to structure Flutter or Dart code, even for a snippet or
  quick question: Dart 3 patterns, Riverpod/BLoC, GoRouter, responsive UI/a11y, widget tests,
  performance, build_runner/CI. Not for Rust (rust-pro), Python (python-pro), or general web UI
  design systems (design-system).
risk: safe
source: local
date_added: "2026-10-29"
---

# Flutter & Dart 3 Production Skill

End-to-end Flutter and Dart 3 engineering: idiomatic Dart 3 types, clean layered architecture, predictable state management, GoRouter navigation, adaptive accessible UI, widget/golden testing, rendering performance, and codegen/CI release.

## Reference Modules (Load Only Needed Topic)
- **Dart 3 Idioms & Lints**: `references/analysis-options-template.yaml` (strict analyzer, `sealed` classes, pattern matching, records, sound null safety).
- **Architecture & Data**: `references/patterns-and-templates.md` (Repository/Service layers, DTOs, offline caching, `Result` error boundaries).
- **State Management**: `references/state-patterns.md` (Riverpod / BLoC / ValueNotifier, scoped providers, proper `dispose()` lifecycle).
- **Navigation & Deep Links**: `references/go-router-setup.md` (`GoRouter` declarative routes, auth redirect guards, typed route params).
- **Responsive UI & Accessibility**: `references/adaptive-and-theme-examples.md` (`LayoutBuilder`, `MediaQuery.sizeOf`, `Semantics`, >= 48dp touch targets, contrast).
- **Testing & Verification**: `references/test-harness-templates.md` (unit/widget/golden tests, avoid `pumpAndSettle()` on infinite spinners, mock boundaries).
- **Performance**: `references/performance-checklist.md` (`const` constructors, `ListView.builder`, `RepaintBoundary`, `compute()` isolates, Impeller).
- **Codegen & CI/CD Release**: `references/github-actions-ci.yml` (`build_runner`, `flutter analyze`, obfuscated `--split-debug-info`, `CFBundleVersion` / `versionCode` bumps).

## When to Use
- Implementing or refactoring Dart 3 / Flutter features, state, navigation, or responsive widgets
- Fixing Flutter widget test hangs (`pumpAndSettle`), `State.dispose` leaks, or frame jank
- Setting up `analysis_options.yaml`, `build_runner`, or iOS/Android release pipelines

## When Not to Use
- Non-Flutter web/HTML UI design (`design-system`, `ux-product-shaper`, `ui-accessibility`)
- Python (`python-pro`) or Rust (`rust-pro`) codebases
- Generic PR diff reviews without Flutter focus (`code-review`)

## Core Principles
1. **Dart 3 Exhaustiveness**: Use `sealed` classes + exhaustive `switch` expressions for UI/async states; prefer `final` fields and immutable models.
2. **Lifecycle & Leak Safety**: Always dispose `AnimationController`, `ScrollController`, and `ChangeNotifier` inside `State.dispose()` before `super.dispose()`.
3. **Bounded Rebuilds**: Scope state consumers (`select` / `BlocSelector`), keep `build()` pure with zero I/O, and use `ListView.builder` + `const` widgets.
4. **Targeted Verification**: Run `flutter analyze` and `flutter test <file>` after edits; use `flutter test --update-goldens` only when visual diffs are intentional.

## Related Skills
- Use **code-review** for pre-merge multi-axis diff inspection.
- Use **debugging-and-error-recovery** when a widget test or build fails unexpectedly.
- Use **precommit-initialization** for repository git hook gates.

## Final Checklist
- [ ] Loaded matching `references/` module for the task area
- [ ] Dart 3 sound null-safety, exhaustive `switch`, and `dispose()` lifecycles verified
- [ ] `flutter analyze` clean and targeted `flutter test` passing
