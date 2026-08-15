"""TraceBudget interactive dashboard.

Serves the sweep + analysis as a live UI: the window cliff curves, the anchor
phase sensitivity, and the gist resolution cliff, plus the minimum-budget
recommendation table.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from tracebudget.analysis import summarize

ROOT = Path(__file__).resolve().parents[3]
STATIC = ROOT / "ui" / "static"

app = FastAPI(title="TraceBudget", description="Memory-budget reliability dashboard")


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/summary")
def api_summary():
    sweep_path = ROOT / "data" / "sweep" / "sweep.json"
    if not sweep_path.exists():
        return JSONResponse({"error": "no sweep data found; run scripts/run_sweep.py first"}, status_code=404)
    return summarize(sweep_path)


@app.get("/sweep.json")
def sweep_json():
    sweep_path = ROOT / "data" / "sweep" / "sweep.json"
    if not sweep_path.exists():
        return JSONResponse({"error": "no sweep data found"}, status_code=404)
    return FileResponse(sweep_path)


app.mount("/static", StaticFiles(directory=STATIC), name="static")
