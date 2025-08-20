from __future__ import annotations
import time
import math
from typing import Optional
from .kv_cache import KVCacheManager
from .scheduler import GenerateRequest

class MockLLM:
    """Simulates prefill/decode, writing KV segments into the cache.
    Each layer writes one segment per (stage, chunk)."""
    def __init__(self, cache: KVCacheManager):
        self.cache = cache

    def _kv_bytes(self, req: GenerateRequest, tokens: int) -> int:
        # size ~ tokens * hidden_size * bytes_per_token_per_layer (already includes layers factor in our config)
        return tokens * req.bytes_per_token_per_layer

    def _priority_for_token(self, req: GenerateRequest, stage_priority: int, token_index: int) -> int:
        p = stage_priority
        if req.retention:
            for r in req.retention.ranges:
                if r.start <= token_index < r.end:
                    p = max(p, r.priority)
        return p

    def prefill(self, req: GenerateRequest, chunk: int = 128, sleep_ms: int = 5):
        stage_priority = req.prefill_priority or req.base_priority
        remaining = req.prompt_len
        token_index = 0
        while remaining > 0:
            step = min(chunk, remaining)
            for layer in range(req.layers):
                priority = self._priority_for_token(req, stage_priority, token_index)
                ttl_ms = None
                if req.retention:
                    for r in req.retention.ranges:
                        if r.start <= token_index < r.end:
                            ttl_ms = r.duration_ms
                            break
                self.cache.put(req.request_id, layer, segment_id=token_index, bytes_used=self._kv_bytes(req, step), priority=priority, ttl_ms=ttl_ms)
            token_index += step
            remaining -= step
            time.sleep(sleep_ms/1000.0)

    def decode(self, req: GenerateRequest, sleep_ms: int = 20):
        stage_priority = req.decode_priority or req.base_priority
        for i in range(req.decode_tokens):
            # Read last prefill segment if present (simulates reuse)
            for layer in range(req.layers):
                # attempt to hit latest segment
                seg = self.cache.get(req.request_id, layer, segment_id=max(0, req.prompt_len - 1))
                if seg is None:
                    # fallback: insert a small decode segment
                    self.cache.put(req.request_id, layer, segment_id=req.prompt_len + i, bytes_used=self._kv_bytes(req, 1), priority=stage_priority, ttl_ms=2000)
                else:
                    # bump priority during decode
                    self.cache.touch_priority(req.request_id, layer, seg.segment_id, max(stage_priority, seg.priority))
            time.sleep(sleep_ms/1000.0)

    def run(self, req: GenerateRequest):
        self.prefill(req)
        self.decode(req)
        return {
            "request_id": req.request_id,
            "generated_tokens": req.decode_tokens,
            "cache_stats": self.cache.stats(),
        }
