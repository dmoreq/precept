# Precept Skill Benchmarks

Local-first benchmark harness for `precept` skills using the `kaggle-benchmarks` SDK and Kaggle Model Proxy.

## Setup & Auth

```bash
cd benchmarks
uv sync
uv run kaggle benchmarks init   # or: uv run kaggle benchmarks auth
uv run kaggle benchmarks quota --format json
uv run kaggle benchmarks tasks models
```

## Usage

1. Review draft cases in `benchmarks/cases/`.
2. Lock approved cases (generates `benchmarks/cases/LOCK.json`):
   ```bash
   uv run python -m precept_bench.cases lock
   ```
3. Estimate cost before calling any paid API:
   ```bash
   uv run python -m precept_bench.run --suite routing --models fast --dry-run
   ```
4. Run evaluation (budget-guarded at 70% of remaining daily quota, cached in `.tmp/benchmarks/ledger.sqlite`):
   ```bash
   uv run python -m precept_bench.run --suite routing --models fast,frontier
   uv run python -m precept_bench.run --suite pilot --models fast,frontier
   ```
5. Generate Markdown report:
   ```bash
   uv run python -m precept_bench.report .tmp/benchmarks/runs/<timestamp>/results.jsonl
   ```

## Offline Tests

```bash
cd benchmarks
uv run pytest -n 4 -q
```
