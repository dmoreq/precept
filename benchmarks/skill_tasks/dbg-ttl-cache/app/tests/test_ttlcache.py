from ttlcache import TTLCache


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def test_get_returns_what_was_set():
    cache = TTLCache(2, 10, Clock())
    cache.set("a", 1)
    assert cache.get("a") == 1


def test_overwriting_a_key_does_not_evict_another_key():
    cache = TTLCache(2, 10, Clock())
    cache.set("a", 1)
    cache.set("b", 2)
    cache.set("b", 3)
    assert cache.get("a") == 1


def test_expired_entry_is_gone():
    clock = Clock()
    cache = TTLCache(2, 10, clock)
    cache.set("a", 1)
    clock.now = 11
    assert cache.get("a") is None
