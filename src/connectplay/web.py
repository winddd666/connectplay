"""FastAPI boundary for the browser application."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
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


app = FastAPI(title="ConnectPlay", version="0.1.0")


def _load(record: GameRecord) -> Position:
    try:
        return Position.from_record(record.model_dump())
    except InvalidRecordError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


def _point_payload(point: tuple[int, int]) -> list[int]:
    return [point[0], point[1]]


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
