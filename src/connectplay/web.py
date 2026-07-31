"""FastAPI boundary for the browser application."""

from __future__ import annotations

import atexit
import json
import multiprocessing
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from connectplay.analysis import analyze
from connectplay.game import (
    RULES_VERSION,
    GameAlreadyOverError,
    InvalidRecordError,
    OccupiedPointError,
    Player,
    Position,
)
from connectplay.search import (
    SearchConfig,
    SearchResult,
    iter_root_parallel_search,
    run_root_parallel_search,
)

MAX_SEARCH_WORKERS = min(8, max(1, os.cpu_count() or 1))
AUTO_SEARCH_WORKERS = min(4, MAX_SEARCH_WORKERS)
AUTO_SEARCH_MAX_SIMULATIONS = 50_000
_search_executor: ProcessPoolExecutor | None = None


class RulesPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: str
    k: int


class GameRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rules: RulesPayload
    moves: list[tuple[int, int]]


class MoveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    record: GameRecord
    point: tuple[int, int] = Field(description="Integer lattice coordinate (x, y)")


class SearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    record: GameRecord
    simulations: int = Field(default=512, ge=32, le=50_000)
    workers: int = Field(default=1, ge=1, le=8)
    seed: int = Field(default=0, ge=0, le=2_147_483_647)


class AutoSearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    record: GameRecord


app = FastAPI(title="ConnectPlay", version="0.1.0")


def _get_search_executor() -> ProcessPoolExecutor:
    global _search_executor
    if _search_executor is None:
        _search_executor = ProcessPoolExecutor(
            max_workers=MAX_SEARCH_WORKERS,
            mp_context=multiprocessing.get_context("spawn"),
        )
    return _search_executor


def _shutdown_search_executor() -> None:
    global _search_executor
    if _search_executor is not None:
        _search_executor.shutdown(wait=True, cancel_futures=True)
        _search_executor = None


atexit.register(_shutdown_search_executor)


def _load(record: GameRecord) -> Position:
    try:
        return Position.from_record(record.model_dump())
    except InvalidRecordError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


def _point_payload(point: tuple[int, int]) -> list[int]:
    return [point[0], point[1]]


def _search_payload(result: SearchResult) -> dict[str, Any]:
    return {
        "source": result.source,
        "rulesVersion": RULES_VERSION,
        "simulations": result.simulations,
        "workers": result.workers,
        "elapsedMs": round(result.elapsed_ms, 3),
        "valueBlack": result.value_black,
        "candidates": [
            {
                "point": _point_payload(candidate.point),
                "visits": candidate.visits,
                "visitShare": candidate.visit_share,
                "valueBlack": candidate.value_black,
                "prior": candidate.prior,
            }
            for candidate in result.candidates
        ],
    }


def _stream_search_payloads(
    position: Position,
    *,
    workers: int,
    max_simulations: int,
):
    for result in iter_root_parallel_search(
        position,
        workers=workers,
        max_simulations=max_simulations,
    ):
        payload = _search_payload(result)
        payload["complete"] = result.simulations == max_simulations
        yield json.dumps(payload, separators=(",", ":")) + "\n"


def position_payload(position: Position) -> dict[str, Any]:
    return {
        "record": position.to_record(),
        "black": [_point_payload(point) for point in sorted(position.black)],
        "white": [_point_payload(point) for point in sorted(position.white)],
        "ply": position.ply,
        "toMove": "black" if position.to_move is Player.BLACK else "white",
        "outcome": position.outcome.value,
        "winner": None if position.winner is None else position.winner.name.lower(),
        "winningRun": [_point_payload(point) for point in position.winning_run],
    }


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "rulesVersion": RULES_VERSION}


@app.post("/api/position")
async def inspect_position(record: GameRecord) -> dict[str, Any]:
    return position_payload(_load(record))


@app.post("/api/move")
async def make_move(request: MoveRequest) -> dict[str, Any]:
    position = _load(request.record)
    try:
        return position_payload(position.place(request.point))
    except OccupiedPointError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except GameAlreadyOverError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@app.post("/api/analyze")
async def analyze_position(record: GameRecord) -> dict[str, Any]:
    result = analyze(_load(record))
    return {
        "source": result.source,
        "valueBlack": result.value_black,
        "candidates": [
            {
                "point": _point_payload(candidate.point),
                "score": candidate.score,
                "weight": candidate.weight,
                "tags": list(candidate.tags),
            }
            for candidate in result.candidates
        ],
    }


@app.post("/api/search")
async def search_position(request: SearchRequest) -> dict[str, Any]:
    if request.workers > MAX_SEARCH_WORKERS:
        raise HTTPException(
            status_code=422,
            detail=f"this host supports at most {MAX_SEARCH_WORKERS} search workers",
        )

    position = _load(request.record)
    result = run_root_parallel_search(
        position,
        SearchConfig(simulations=request.simulations, seed=request.seed),
        workers=request.workers,
        executor=_get_search_executor() if request.workers > 1 else None,
    )
    return _search_payload(result)


@app.post("/api/search/stream")
async def stream_search_position(request: AutoSearchRequest) -> StreamingResponse:
    position = _load(request.record)
    if position.is_terminal:
        raise HTTPException(status_code=409, detail="cannot search a terminal position")
    return StreamingResponse(
        _stream_search_payloads(
            position,
            workers=AUTO_SEARCH_WORKERS,
            max_simulations=AUTO_SEARCH_MAX_SIMULATIONS,
        ),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


def _install_frontend() -> None:
    frontend_dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    assets = frontend_dist / "assets"
    index = frontend_dist / "index.html"
    if not index.exists():
        return

    app.mount("/assets", StaticFiles(directory=assets), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    async def frontend(path: str) -> FileResponse:
        candidate = (frontend_dist / path).resolve()
        if candidate.is_relative_to(frontend_dist) and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(index)


_install_frontend()


def main() -> None:
    import uvicorn

    uvicorn.run("connectplay.web:app", host="127.0.0.1", port=8000, reload=True)
