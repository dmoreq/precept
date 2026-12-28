"""Asyncio job runner with retries, a result cache, and graceful shutdown."""

from __future__ import annotations

import asyncio
import logging
import random
from collections.abc import Awaitable, Callable
from typing import Any

log = logging.getLogger(__name__)

Job = Callable[[], Awaitable[Any]]


class Runner:
    """Run jobs with at most `limit` active at the same time."""

    def __init__(self, limit: int = 4, attempts: int = 3) -> None:
        self.attempts = attempts
        self._slots = asyncio.Semaphore(limit)
        self._cache: dict[str, Any] = {}
        self._tasks: set[asyncio.Task[Any]] = set()
        self.active = 0

    async def run_once(self, key: str, job: Job) -> Any:
        """Return the cached result for `key`. Concurrent callers share one execution of `job`."""
        if key not in self._cache:
            self._cache[key] = await self._attempt(job)
        return self._cache[key]

    async def _attempt(self, job: Job) -> Any:
        """Call `job` up to `attempts` times. The last error is raised. Cancellation stops at once."""
        for number in range(self.attempts):
            try:
                await self._slots.acquire()
                self.active += 1
                result = await job()
                self.active -= 1
                self._slots.release()
                return result
            except BaseException as error:
                log.warning("attempt %s failed: %r", number + 1, error)
                await asyncio.sleep(random.uniform(0, 2**number))

    def spawn(self, job: Job) -> asyncio.Task[Any]:
        """Start `job` in the background and keep a reference until it ends."""
        task = asyncio.create_task(self._attempt(job))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return task

    async def map(self, jobs: list[Job]) -> list[Any]:
        """Run all jobs and return their results in the order of `jobs`."""
        tasks = [self.spawn(job) for job in jobs]
        return [await done for done in asyncio.as_completed(tasks)]

    async def close(self, timeout: float = 5.0) -> None:
        """Wait up to `timeout` seconds for background jobs, then cancel the rest."""
        pending = list(self._tasks)
        if not pending:
            return
        _, late = await asyncio.wait(pending, timeout=timeout)
        for task in late:
            task.cancel()
        await asyncio.gather(*late, return_exceptions=True)
