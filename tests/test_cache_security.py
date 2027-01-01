"""Cache serialization safety (ECC security pass, 2027-01-01).

The Redis cache previously used pickle: anyone able to write a cache entry
(shared/compromised Redis) would get code execution on read. Values are now
JSON-only; non-JSON entries are a cache miss. Cache keys must also be stable
across processes (built-in hash() is randomized per process).
"""

from datetime import datetime, timezone

import pytest

from app.services.cache_service import CacheService, stable_cache_key


class FakeRedis:
    def __init__(self):
        self.store = {}

    async def get(self, key):
        return self.store.get(key)

    async def set(self, key, value):
        self.store[key] = value
        return True

    async def setex(self, key, expire, value):
        self.store[key] = value
        return True


def make_service():
    svc = CacheService(redis_client=FakeRedis())
    svc._initialized = True
    return svc


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "value",
    ["otp-code", 42, 3.5, True, {"content": "hi", "tokens": 7}, [{"id": 1}]],
)
async def test_json_roundtrip(value):
    svc = make_service()
    assert await svc.set("k", value, expire=60)
    assert await svc.get("k") == value


@pytest.mark.asyncio
async def test_datetime_values_serialize_as_iso():
    svc = make_service()
    when = datetime(2027, 1, 1, tzinfo=timezone.utc)
    assert await svc.set("k", {"created_at": when})
    assert await svc.get("k") == {"created_at": "2027-01-01T00:00:00+00:00"}


@pytest.mark.asyncio
async def test_pickle_payload_is_never_executed():
    svc = make_service()

    # Hand-written pickle opcode stream that would run os.system if loaded.
    # It is never unpickled, so nothing executes; it is just a cache miss.
    svc.redis_client.store["evil"] = b"cos\nsystem\n(S'echo pwned'\ntR."
    assert await svc.get("evil", default="miss") == "miss"


@pytest.mark.asyncio
async def test_garbage_entry_is_cache_miss():
    svc = make_service()
    svc.redis_client.store["k"] = b"\x80\x04not-json"
    assert await svc.get("k", default=None) is None


def test_stable_cache_key_is_deterministic_and_sensitive():
    assert stable_cache_key("prompt") == stable_cache_key("prompt")
    assert stable_cache_key("prompt") != stable_cache_key("other")
    # Dict ordering must not change the key.
    assert stable_cache_key(sorted({"a": 1, "b": 2}.items())) == stable_cache_key(
        sorted({"b": 2, "a": 1}.items())
    )
    assert len(stable_cache_key("x")) == 32
