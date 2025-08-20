from __future__ import annotations
from pydantic import BaseModel, Field
from typing import List, Optional

class RetentionRange(BaseModel):
    start: int
    end: int
    priority: int
    duration_ms: int

class RetentionConfig(BaseModel):
    ranges: List[RetentionRange] = Field(default_factory=list)

class GenerateRequest(BaseModel):
    request_id: str
    prompt_len: int = 512
    decode_tokens: int = 64
    layers: int = 16
    hidden_size: int = 512
    bytes_per_token_per_layer: int = 2048  # simulated KV footprint
    base_priority: int = 50
    prefill_priority: Optional[int] = 40
    decode_priority: Optional[int] = 100
    retention: Optional[RetentionConfig] = None
