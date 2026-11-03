"""One in-flight operation per key, bounded cache, and shared failure cooldown."""
import asyncio
import time
from collections import OrderedDict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any


class RequestPacer:
    """Space request starts using a monotonic clock; no bursts after idle time."""
    def __init__(self, interval: float):
        self.interval = interval
        self.next_start = 0.0
        self.lock = asyncio.Lock()

    async def wait(self):
        async with self.lock:
            delay = self.next_start - time.monotonic()
            if delay > 0:
                await asyncio.sleep(delay)
            self.next_start = time.monotonic() + self.interval


@dataclass
class Entry:
    value: Any
    expires: float
    error: Exception | None = None


class AsyncTTLCache:
    def __init__(self, max_keys: int = 32):
        self.entries: OrderedDict[str, Entry] = OrderedDict()
        self.tasks: dict[str, asyncio.Task] = {}
        self.max_keys = max_keys
        self.hits = self.misses = self.shared = self.failures = 0

    async def get(self, key: str, ttl: float, factory: Callable[[], Awaitable], *, error_ttl: float = 3):
        entry = self.entries.get(key)
        if entry and time.monotonic() < entry.expires:
            self.hits += 1
            self.entries.move_to_end(key)
            if entry.error:
                raise entry.error
            return entry.value
        task = self.tasks.get(key)
        if task is None:
            if len(self.tasks) >= self.max_keys:
                raise RuntimeError("Market-data refresh capacity reached")
            self.misses += 1
            task = asyncio.create_task(self._fill(key, ttl, error_ttl, factory))
            self.tasks[key] = task
            task.add_done_callback(lambda done: None if done.cancelled() else done.exception())
        else:
            self.shared += 1
        return await asyncio.shield(task)

    async def _fill(self, key, ttl, error_ttl, factory):
        try:
            value = await factory()
            self.entries[key] = Entry(value, time.monotonic() + ttl)
            return value
        except Exception as exc:
            self.failures += 1
            cooldown = max(error_ttl, getattr(exc, "retry_after", 0))
            self.entries[key] = Entry(None, time.monotonic() + cooldown, exc)
            raise
        finally:
            self.tasks.pop(key, None)
            while len(self.entries) > self.max_keys:
                self.entries.popitem(last=False)

    def stats(self):
        return {"hits": self.hits, "misses": self.misses, "shared": self.shared,
                "failures": self.failures, "in_flight": len(self.tasks), "entries": len(self.entries)}

    async def close(self):
        tasks = list(self.tasks.values())
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        self.entries.clear()
