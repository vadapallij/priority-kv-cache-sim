import time
from app.kv_cache import KVCacheManager

def test_eviction_lowest_priority_first():
    kv = KVCacheManager(capacity_bytes=100)
    # insert three entries of 40 bytes each -> forces eviction
    kv.put("a", 0, 0, 40, priority=10)
    kv.put("b", 0, 0, 40, priority=20)
    kv.put("c", 0, 0, 40, priority=30)  # should evict "a" to fit (total 120 -> evict 40)
    assert ("a",0,0) not in kv.entries
    assert ("b",0,0) in kv.entries and ("c",0,0) in kv.entries

def test_ttl_expires():
    kv = KVCacheManager(capacity_bytes=1000)
    kv.put("a",0,0,100, priority=10, ttl_ms=50)
    time.sleep(0.06)
    e = kv.get("a",0,0)
    assert e is None
