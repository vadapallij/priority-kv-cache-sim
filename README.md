# Priority-Based KV Caching (LLM Simulation)

This project demonstrates **priority-based KV cache management** for LLM-like workloads on a **MacBook (no GPU required)**. 
It simulates a model with *prefill* and *decode* stages, a **KV cache**, and a **priority-aware eviction policy** that keeps high-priority segments in memory.

## Highlights
- Prefill vs Decode priorities (decode > prefill by default).
- Per-request custom priorities (e.g., premium user).
- Retention ranges by token index with TTL-like durations.
- LRU-within-priority eviction: evict lowest priority first; break ties by least recent access.
- HTTP API with FastAPI to submit requests and stream tokens (simulated).
- Load generator to produce concurrent traffic and visualize cache stats.
- Pure Python + NumPy (no PyTorch), so it runs anywhere.

> Optional: plug a real model (llama.cpp or transformers) later; the cache manager API is isolated.

---

## Quickstart

```bash
# 1) Create a virtualenv (recommended)
python3 -m venv .venv && source .venv/bin/activate

# 2) Install deps
pip install -r requirements.txt

# 3) Run the server
python -m app.server
# Server runs on http://127.0.0.1:8000

# 4) In a new terminal, simulate concurrent traffic
python scripts/simulate_load.py --concurrency 4 --seconds 20
```

You’ll see **cache hits/misses**, **evictions**, and **per-stage priorities** in the logs.

---

## API

### `POST /generate`

Simulate a request.

**Body**:
```json
{
  "request_id": "abc123",
  "prompt_len": 512,
  "decode_tokens": 64,
  "base_priority": 50,
  "prefill_priority": 30,
  "decode_priority": 100,
  "retention": {
    "ranges": [{"start": 0, "end": 256, "priority": 90, "duration_ms": 60000}]
  }
}
```

Notes:
- `base_priority` applies to the whole request unless overridden by stage or ranges.
- `prefill_priority` / `decode_priority` override per stage.
- `retention.ranges` lets you pin specific token windows with higher priority and TTL-like lifetimes.

---

## Design Overview

- `KVCacheManager` tracks cache entries: `(request_id, layer, segment_id)` → bytes used, priority, last_access, optional expiry.
- When memory is full, it evicts **lowest-priority entries first** using a min-heap, then by **LRU** if equal priority.
- Stages:
  - **Prefill**: processes the prompt; large cache footprint, lower priority.
  - **Decode**: token-by-token; small footprint, higher priority (latency-sensitive).

---

## Structure
```
app/
  kv_cache.py        # CacheEntry + KVCacheManager (eviction, stats)
  scheduler.py       # Request model + priority policy utils
  mock_llm.py        # Simulated prefill/decode using KV cache
  server.py          # FastAPI app with /generate
  config.yaml        # Default cache capacity & policy
scripts/
  simulate_load.py   # Load generator to create mixed traffic
tests/
  test_cache.py      # Unit tests for eviction logic
```

---

## Next Steps (optional)
- Replace `mock_llm.py` with llama.cpp or transformers.
- Add **business-tier priorities** via headers (e.g., `X-Tier: premium`).
- Persist metrics and plot with a tiny dashboard.
- Add *decode KV reuse* across follow-up turns with the same `request_id`.

---

## License
MIT
