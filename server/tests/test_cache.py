import asyncio

import pytest

from app.cache import TTLCache


@pytest.fixture
def clock():
    state = {"now": 0.0}

    def reader() -> float:
        return state["now"]

    reader.set = lambda v: state.__setitem__("now", v)
    return reader


async def test_cold_miss_calls_loader_once(clock):
    cache = TTLCache(now=clock)
    calls = 0

    async def loader():
        nonlocal calls
        calls += 1
        return "value"

    result = await cache.get_or_fetch("k", loader, ttl=10)

    assert result == "value"
    assert calls == 1


async def test_warm_hit_does_not_call_loader(clock):
    cache = TTLCache(now=clock)
    calls = 0

    async def loader():
        nonlocal calls
        calls += 1
        return calls

    await cache.get_or_fetch("k", loader, ttl=10)
    clock.set(5)
    second = await cache.get_or_fetch("k", loader, ttl=10)

    assert second == 1
    assert calls == 1


async def test_expired_entry_refetches(clock):
    cache = TTLCache(now=clock)
    calls = 0

    async def loader():
        nonlocal calls
        calls += 1
        return calls

    await cache.get_or_fetch("k", loader, ttl=10)
    clock.set(11)
    second = await cache.get_or_fetch("k", loader, ttl=10)

    assert second == 2
    assert calls == 2


async def test_concurrent_misses_coalesce(clock):
    cache = TTLCache(now=clock)
    calls = 0
    release = asyncio.Event()

    async def loader():
        nonlocal calls
        calls += 1
        await release.wait()
        return calls

    task_a = asyncio.create_task(cache.get_or_fetch("k", loader, ttl=10))
    task_b = asyncio.create_task(cache.get_or_fetch("k", loader, ttl=10))
    await asyncio.sleep(0)
    release.set()

    a, b = await asyncio.gather(task_a, task_b)

    assert a == b == 1
    assert calls == 1
