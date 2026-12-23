"""Short-lived cache for the Alpaca asset catalogue."""

import time

TTL_SECONDS = 60.0
_CACHE: tuple[str, float, list] | None = None


def get(key):
    """Return cached assets for key while the entry is still fresh."""
    global _CACHE
    if _CACHE is not None and _CACHE[0] == key and _CACHE[1] > time.time():
        return _CACHE[2]
    return None


def set(key, assets):
    """Store assets under key for the cache TTL."""
    global _CACHE
    _CACHE = (key, time.time() + TTL_SECONDS, assets)


def clear():
    """Drop the cached catalogue (used by tests)."""
    global _CACHE
    _CACHE = None
