from __future__ import annotations
import os, yaml
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from .kv_cache import KVCacheManager
from .scheduler import GenerateRequest
from .mock_llm import MockLLM
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi import Request

templates = Jinja2Templates(directory="app/templates")
history = []
CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.yaml")

def load_config():
    with open(CONFIG_PATH, "r") as f:
        return yaml.safe_load(f)

cfg = load_config()
cache = KVCacheManager(capacity_bytes=cfg.get("capacity_bytes", 64_000_000))
llm = MockLLM(cache)

app = FastAPI(title="Priority KV Cache Simulator")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
@app.get("/metrics.json")
def metrics():
    from datetime import datetime
    stats = cache.stats()
    stats["t"] = datetime.now().strftime("%H:%M:%S")
    history.append(stats)
    if len(history) > 100:  # keep last 100 samples
        history.pop(0)
    return {"history": history}

@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request):
    return templates.TemplateResponse("dashboard.html", {"request": request})

@app.get("/health")
def health():
    return {"ok": True, "stats": cache.stats()}
@app.get("/metrics.json")
def metrics():
    from datetime import datetime
    stats = cache.stats()
    stats["t"] = datetime.now().strftime("%H:%M:%S")
    history.append(stats)
    if len(history) > 100:
        history.pop(0)
    return {"history": history}

@app.post("/generate")
def generate(req: GenerateRequest):
    result = llm.run(req)
    return {"result": result}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.server:app", host="127.0.0.1", port=8000, reload=True)

