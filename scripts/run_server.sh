#!/usr/bin/env bash
set -euo pipefail
export PYTHONPATH=.
uvicorn app.server:app --host 127.0.0.1 --port 8000 --reload
