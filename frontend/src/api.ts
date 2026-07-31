import type {
  AnalysisPayload,
  AutoSearchPayload,
  GameRecord,
  Point,
  PositionPayload,
  SearchPayload,
  SearchRequest,
} from "./types";

async function request<T>(path: string, body: unknown, signal?: AbortSignal): Promise<T> {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
  if (!response.ok) {
    const payload = (await response.json().catch(() => null)) as { detail?: string } | null;
    throw new Error(payload?.detail ?? `Request failed (${response.status})`);
  }
  return (await response.json()) as T;
}

export function inspectPosition(record: GameRecord, signal?: AbortSignal): Promise<PositionPayload> {
  return request<PositionPayload>("/api/position", record, signal);
}

export function makeMove(
  record: GameRecord,
  point: Point,
  signal?: AbortSignal,
): Promise<PositionPayload> {
  return request<PositionPayload>("/api/move", { record, point }, signal);
}

export function analyzePosition(record: GameRecord, signal?: AbortSignal): Promise<AnalysisPayload> {
  return request<AnalysisPayload>("/api/analyze", record, signal);
}

export function searchPosition(payload: SearchRequest, signal?: AbortSignal): Promise<SearchPayload> {
  return request<SearchPayload>("/api/search", payload, signal);
}

export async function streamSearchPosition(
  record: GameRecord,
  onSnapshot: (snapshot: AutoSearchPayload) => void,
  signal?: AbortSignal,
): Promise<void> {
  const response = await fetch("/api/search/stream", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ record }),
    signal,
  });
  if (!response.ok) {
    const payload = (await response.json().catch(() => null)) as { detail?: string } | null;
    throw new Error(payload?.detail ?? `Request failed (${response.status})`);
  }
  if (!response.body) throw new Error("Search stream is unavailable");

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  const consumeLines = (flush: boolean) => {
    buffer += decoder.decode(undefined, { stream: !flush });
    const lines = buffer.split("\n");
    buffer = flush ? "" : (lines.pop() ?? "");
    for (const line of lines) {
      if (line.trim()) onSnapshot(JSON.parse(line) as AutoSearchPayload);
    }
    if (flush && buffer.trim()) onSnapshot(JSON.parse(buffer) as AutoSearchPayload);
  };

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() ?? "";
    for (const line of lines) {
      if (line.trim()) onSnapshot(JSON.parse(line) as AutoSearchPayload);
    }
  }
  consumeLines(true);
}
