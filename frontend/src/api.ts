import type { AnalysisPayload, GameRecord, Point, PositionPayload } from "./types";

async function request<T>(path: string, body: unknown): Promise<T> {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const payload = (await response.json().catch(() => null)) as { detail?: string } | null;
    throw new Error(payload?.detail ?? `Request failed (${response.status})`);
  }
  return (await response.json()) as T;
}

export function inspectPosition(record: GameRecord): Promise<PositionPayload> {
  return request<PositionPayload>("/api/position", record);
}

export function makeMove(record: GameRecord, point: Point): Promise<PositionPayload> {
  return request<PositionPayload>("/api/move", { record, point });
}

export function analyzePosition(record: GameRecord): Promise<AnalysisPayload> {
  return request<AnalysisPayload>("/api/analyze", record);
}
