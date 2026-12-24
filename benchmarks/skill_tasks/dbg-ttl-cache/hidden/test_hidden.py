from ttlcache import TTLCache


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def make(maxsize=2, ttl=10):
    clock = Clock()
    return TTLCache(maxsize, ttl, clock), clock


def test_overwrite_keeps_other_key():
    cache, _ = make()
    cache.set("a", 1)
    cache.set("b", 2)
    cache.set("b", 3)
    assert (cache.get("a"), cache.get("b")) == (1, 3)


def test_overwrite_refreshes_recency():
    cache, _ = make()
    cache.set("a", 1)
    cache.set("b", 2)
    cache.set("a", 3)
    cache.set("c", 4)
    assert cache.get("b") is None and cache.get("a") == 3


def test_get_does_not_extend_expiry():
    cache, clock = make()
    cache.set("a", 1)
    clock.now = 6
    assert cache.get("a") == 1
    clock.now = 12
    assert cache.get("a") is None


def test_expired_entries_do_not_cause_eviction():
    cache, clock = make()
    cache.set("live", 1)
    clock.now = 1
    cache.set("later", 2)
    cache.get("live")
    clock.now = 10.5
    cache.set("new", 3)
    assert cache.get("later") == 2


def test_len_ignores_expired():
    cache, clock = make()
    cache.set("a", 1)
    clock.now = 11
    assert len(cache) == 0


def test_loader_result_none_is_cached():
    cache, _ = make()
    calls = []
    for _ in range(2):
        cache.get_or_load("k", lambda: calls.append(1))
    assert len(calls) == 1


def test_falsy_values_are_hits():
    cache, _ = make()
    cache.set("zero", 0)
    assert cache.get_or_load("zero", lambda: 9) == 0
