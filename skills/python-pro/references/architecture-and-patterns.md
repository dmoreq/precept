# Python Architecture, Layout & Subsystem Assessment

Decision-making for Python architecture: framework selection, `src/` layout, ADRs, and unifying existing workflows without speculative abstractions.

## 1. Framework Selection & Layout
- **API / microservices / AI serving** -> FastAPI
- **Full-stack / CMS / admin-heavy** -> Django
- **Simple service / small CLI (< 300 LOC)** -> Flask or flat module
- **Background workers** -> Celery, ARQ, or equivalent
- **Production Libraries & Services**: Use `src/<package_name>/` layout to prevent accidental working-tree imports; verify the built wheel outside the checkout (`references/standalone-distribution.md`).
- **External Config**: Use `pydantic-settings` (`BaseSettings`) at trust boundaries.

## 2. Existing Subsystem Assessment
1. Read module boundaries, public exports, dependency manifests, representative callers, and behavioral tests before judging the design.
2. Separate four questions: architectural cohesion, behavioral correctness, domain generalization, and measured efficiency. Evidence for one does not establish the others.
3. Trace suspected defects through callers; distinguish an internal component's contract from an end-to-end failure.
4. Audit evaluation assertions before trusting benchmark labels (compare fixture fields with fields actually checked).
5. Run targeted verification and bounded probes; report failures without silently fixing snapshots during a read-only assessment.
6. Present a verdict by dimension with `path:line` evidence, observed outputs, strengths, limitations, and prioritized minimal changes.

For grammar, lexer, or normalization subsystems, load `references/parser-generalization.md`.

## 3. Unifying Existing Workflows Without Speculative Abstractions
1. Name workflows by functionality rather than customer segment or input source. Separate workflow, intent, execution target, storage schema, and transport.
2. Build an explicit supported workflow/schema matrix before proposing interfaces. Reject unsupported combinations before I/O; future combinations justify a seam, not empty registries.
3. Trace the complete observable stage sequence through callers (retrieval -> ranking -> dedup -> refinement -> personalization).
4. Put DSL, fallback queries, projections, nested semantics, and decoding under schema ownership; normalize only consumed evidence.
5. Preserve distinct result and score semantics; share dependency wiring and genuinely identical utilities only.
6. Lock stage order, mutation ownership, early stops, batching, candidate budgets, and consumer compatibility before extraction.
7. Require paired per-case parity for mechanical migration, plus separate `python-performance` measurements.
8. Introduce functional aliases first, extract boundaries next, and move package layout last.
