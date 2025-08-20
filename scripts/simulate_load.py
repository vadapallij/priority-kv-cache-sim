import argparse, asyncio, httpx, random, time, uuid
from rich.console import Console
from rich.table import Table

console = Console()

def make_payload(i: int):
    rid = str(uuid.uuid4())[:8]
    premium = (i % 4 == 0)
    return {
        "request_id": rid,
        "prompt_len": random.choice([256, 512, 1024, 1536]),
        "decode_tokens": random.choice([32, 64, 128]),
        "layers": 12,
        "hidden_size": 512,
        "bytes_per_token_per_layer": 1024,
        "base_priority": 50,
        "prefill_priority": 30 if not premium else 70,
        "decode_priority": 100 if not premium else 120,
        "retention": {
            "ranges": [
                {"start": 0, "end": 256, "priority": 90 if not premium else 110, "duration_ms": 20000}
            ]
        }
    }

async def worker(idx: int, seconds: int):
    end = time.time() + seconds
    url = "http://127.0.0.1:8000/generate"
    async with httpx.AsyncClient(timeout=60.0) as client:
        while time.time() < end:
            payload = make_payload(idx)
            try:
                r = await client.post(url, json=payload)
                r.raise_for_status()
                data = r.json()["result"]["cache_stats"]
                console.log(f"[worker {idx}] entries={data['entries']} used={data['used_bytes']}/{data['capacity_bytes']} evict={data['evictions']} hits={data['hits']} misses={data['misses']}")
            except Exception as e:
                console.log(f"[worker {idx}] error: {e}")
            await asyncio.sleep(0.1)

async def main(concurrency: int, seconds: int):
    await asyncio.gather(*(worker(i, seconds) for i in range(concurrency)))
    console.rule("Done")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--seconds", type=int, default=15)
    args = ap.parse_args()
    asyncio.run(main(args.concurrency, args.seconds))
