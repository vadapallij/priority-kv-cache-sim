from __future__ import annotations
import time
import heapq
from dataclasses import dataclass, field
from typing import Dict, Tuple, Optional, List

@dataclass(order=True)
class PrioritizedItem:
    sort_key: Tuple[int, float]  # (priority, last_access) for min-heap (lower = evict first)
    key: Tuple[str, int, int] = field(compare=False)  # (request_id, layer, segment_id)

@dataclass
class CacheEntry:
    request_id: str
    layer: int
    segment_id: int
    bytes_used: int
    priority: int
    last_access: float
    expires_at: Optional[float] = None

class KVCacheManager:
    def __init__(self, capacity_bytes: int):
        self.capacity_bytes = capacity_bytes
        self.used_bytes = 0
        self.entries: Dict[Tuple[str,int,int], CacheEntry] = {}
        self.heap: List[PrioritizedItem] = []
        self.hits = 0
        self.misses = 0
        self.evictions = 0

    def _now(self) -> float:
        return time.time()

    def _push_heap(self, entry: CacheEntry) -> None:
        heapq.heappush(self.heap, PrioritizedItem((entry.priority, entry.last_access), (entry.request_id, entry.layer, entry.segment_id)))

    def _rebuild_heap(self) -> None:
        self.heap.clear()
        for e in self.entries.values():
            self._push_heap(e)
        heapq.heapify(self.heap)

    def _evict_one(self) -> Optional[CacheEntry]:
        while self.heap:
            item = heapq.heappop(self.heap)
            key = item.key
            entry = self.entries.get(key)
            if not entry:
                continue
            # Reject stale heap entries whose priority / last_access changed
            if (item.sort_key != (entry.priority, entry.last_access)):
                # Skip; reinsert with updated key
                self._push_heap(entry)
                continue
            # Check expiry
            if entry.expires_at is not None and entry.expires_at <= self._now():
                # expired => evict
                del self.entries[key]
                self.used_bytes -= entry.bytes_used
                self.evictions += 1
                return entry
            # Evict by policy (lowest priority/LRU)
            del self.entries[key]
            self.used_bytes -= entry.bytes_used
            self.evictions += 1
            return entry
        return None

    def _ensure_capacity(self, needed_bytes: int) -> None:
        while self.used_bytes + needed_bytes > self.capacity_bytes and self.entries:
            self._evict_one()

    def put(self, request_id: str, layer: int, segment_id: int, bytes_used: int, priority: int, ttl_ms: Optional[int]=None) -> None:
        key = (request_id, layer, segment_id)
        now = self._now()
        expires_at = (now + ttl_ms/1000.0) if ttl_ms else None
        if key in self.entries:
            # update existing
            e = self.entries[key]
            self.used_bytes -= e.bytes_used
        self._ensure_capacity(bytes_used)
        e = CacheEntry(request_id, layer, segment_id, bytes_used, priority, now, expires_at)
        self.entries[key] = e
        self.used_bytes += bytes_used
        self._push_heap(e)

    def get(self, request_id: str, layer: int, segment_id: int) -> Optional[CacheEntry]:
        key = (request_id, layer, segment_id)
        e = self.entries.get(key)
        if e is None:
            self.misses += 1
            return None
        # expiry check
        if e.expires_at is not None and e.expires_at <= self._now():
            # expired: remove and miss
            del self.entries[key]
            self.used_bytes -= e.bytes_used
            self.misses += 1
            self._rebuild_heap()
            return None
        # hit: refresh last_access and heap
        e.last_access = self._now()
        self.hits += 1
        self._rebuild_heap()
        return e

    def touch_priority(self, request_id: str, layer: int, segment_id: int, new_priority: int) -> None:
        key = (request_id, layer, segment_id)
        e = self.entries.get(key)
        if not e:
            return
        e.priority = new_priority
        e.last_access = self._now()
        self._rebuild_heap()

    def stats(self) -> dict:
        return {
            "capacity_bytes": self.capacity_bytes,
            "used_bytes": self.used_bytes,
            "entries": len(self.entries),
            "hits": self.hits,
            "misses": self.misses,
            "evictions": self.evictions,
        }

    def purge_request(self, request_id: str) -> int:
        to_delete = [k for k in self.entries if k[0] == request_id]
        freed = 0
        for k in to_delete:
            freed += self.entries[k].bytes_used
            del self.entries[k]
        self.used_bytes -= freed
        self._rebuild_heap()
        return freed
