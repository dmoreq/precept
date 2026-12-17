# Python Concurrency & Resumable Batch Pipelines

Select the concurrency or parallelism model for the workload, enforce structured concurrency, and bound in-flight resources.

## 1. Decision Guide

| Workload | Model | Avoid | Why |
| :--- | :--- | :--- | :--- |
| High I/O wait | **`asyncio`** | `multiprocessing` | Many waiters, low memory |
| CPU-bound (GIL build) | **`ProcessPoolExecutor`** | Pure `asyncio` | Bypass GIL across cores |
| CPU-bound (free-threaded CPython) | Threads or processes as measured | Assuming GIL still applies | Confirm with `python-performance` |
| Simple blocking I/O / legacy SDK | **`ThreadPoolExecutor`** | Full async rewrite | Cheap concurrency for blocking C/sync code |
| Mixed I/O + CPU | **`asyncio` + ProcessPool offload** | CPU on the event loop | Keep the loop responsive |

## 2. Core Principles
1. Match model to workload; do not force async onto simple sync or CPU-only jobs.
2. Structured concurrency: `asyncio.TaskGroup` (3.11+) over fire-and-forget `gather`.
3. Never block the event loop: blocking I/O -> `ThreadPoolExecutor`; heavy CPU -> `ProcessPoolExecutor`.
4. Timeouts, cancellation (`asyncio.CancelledError`), and resource cleanup by default.

## 3. Resumable & Rate-Limited Remote Batch Pipelines
1. **Freeze Manifests Before Dispatch**: Inspect input schema and partition counts first. Persist fixed-seed sampled IDs and partition manifests before issuing requests so interrupted runs resume deterministically without re-sampling.
2. **Separate Worker Concurrency from Transport Rate Limits**: Enforce rate limits (`requests/sec`) at the HTTP transport boundary (charging every attempt, including retries) rather than assuming worker count caps QPS.
3. **Atomic Batch Checkpoints**: Bound in-flight futures (`asyncio.Semaphore` or bounded queue). Write completed batches via atomic temp-file rename stamped with manifest/source hashes.
4. **Separate Transport Failures from Empty Results**: Validate both HTTP status and payload (proxies may wrap 4xx/5xx inside HTTP 200). Retry only transient network/5xx/429 errors; fail fast on permanent 4xx; treat valid zero-hit responses as completed.
5. **Cooperative Stop & Accounting**: Check OS process tables before relaunching, support cooperative stop-after-partition signals, and verify `completed + failed == input_total`.

## 4. Parallel CPU (`ProcessPoolExecutor`)
- Process spawn and IPC serialization are expensive; batch coarse chunks rather than dispatching tiny per-item tasks.
- Arguments and return values must be picklable (or use `multiprocessing.shared_memory`).
