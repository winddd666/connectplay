import {
  Download,
  LocateFixed,
  Redo2,
  Trash2,
  Undo2,
  Upload,
  X,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { analyzePosition, inspectPosition, makeMove, streamSearchPosition } from "./api";
import { BoardCanvas, type BoardHandle, type HeatmapCandidate } from "./BoardCanvas";
import type {
  AnalysisPayload,
  GameRecord,
  Point,
  PositionPayload,
  SearchPayload,
} from "./types";

const K_VALUES = [4, 5, 6, 7] as const;
const TOP_CANDIDATES = 8;

type SearchStatus = "idle" | "running" | "completed" | "failed";

function emptyRecord(k: number): GameRecord {
  return { rules: { version: "rules-v1", k }, moves: [] };
}

function statusText(position: PositionPayload): string {
  if (position.winner === "black") return "黑方胜";
  if (position.winner === "white") return "白方胜";
  return position.toMove === "black" ? "黑方落子" : "白方落子";
}

function isAbortError(caught: unknown): boolean {
  return caught instanceof DOMException && caught.name === "AbortError";
}

function messageFrom(caught: unknown, fallback: string): string {
  return caught instanceof Error ? caught.message : fallback;
}

export default function App() {
  const boardRef = useRef<BoardHandle>(null);
  const importRef = useRef<HTMLInputElement>(null);
  const positionControllerRef = useRef<AbortController | null>(null);
  const analysisControllerRef = useRef<AbortController | null>(null);
  const searchControllerRef = useRef<AbortController | null>(null);
  const positionSequenceRef = useRef(0);
  const analysisSequenceRef = useRef(0);
  const searchSequenceRef = useRef(0);

  const [position, setPosition] = useState<PositionPayload | null>(null);
  const [analysis, setAnalysis] = useState<AnalysisPayload | null>(null);
  const [analysisPending, setAnalysisPending] = useState(false);
  const [redo, setRedo] = useState<Point[]>([]);
  const [pending, setPending] = useState(false);
  const [mode, setMode] = useState<"play" | "analyze">("analyze");
  const [error, setError] = useState<string | null>(null);
  const [searchResult, setSearchResult] = useState<SearchPayload | null>(null);
  const [searchStatus, setSearchStatus] = useState<SearchStatus>("idle");
  const [searchError, setSearchError] = useState<string | null>(null);

  const cancelSearch = useCallback(() => {
    searchSequenceRef.current += 1;
    searchControllerRef.current?.abort();
    searchControllerRef.current = null;
    setSearchResult(null);
    setSearchError(null);
    setSearchStatus("idle");
  }, []);

  const runPositionRequest = useCallback(
    async (
      operation: (signal: AbortSignal) => Promise<PositionPayload>,
      failureMessage: string,
    ): Promise<PositionPayload | null> => {
      positionControllerRef.current?.abort();
      analysisSequenceRef.current += 1;
      analysisControllerRef.current?.abort();
      analysisControllerRef.current = null;
      cancelSearch();

      const controller = new AbortController();
      const sequence = ++positionSequenceRef.current;
      positionControllerRef.current = controller;
      setPending(true);
      setAnalysis(null);
      setAnalysisPending(false);
      setError(null);

      try {
        const nextPosition = await operation(controller.signal);
        if (controller.signal.aborted || sequence !== positionSequenceRef.current) return null;
        setPosition(nextPosition);
        return nextPosition;
      } catch (caught) {
        if (!isAbortError(caught) && sequence === positionSequenceRef.current) {
          setError(messageFrom(caught, failureMessage));
        }
        return null;
      } finally {
        if (sequence === positionSequenceRef.current) {
          positionControllerRef.current = null;
          setPending(false);
        }
      }
    },
    [cancelSearch],
  );

  const load = useCallback(
    (record: GameRecord, failureMessage = "无法读取局面") =>
      runPositionRequest((signal) => inspectPosition(record, signal), failureMessage),
    [runPositionRequest],
  );

  useEffect(() => {
    void load(emptyRecord(5));
  }, [load]);

  useEffect(() => {
    if (!position) return;
    analysisControllerRef.current?.abort();
    const controller = new AbortController();
    const sequence = ++analysisSequenceRef.current;
    analysisControllerRef.current = controller;
    setAnalysisPending(true);

    void analyzePosition(position.record, controller.signal)
      .then((result) => {
        if (!controller.signal.aborted && sequence === analysisSequenceRef.current) {
          setAnalysis(result);
        }
      })
      .catch((caught) => {
        if (!isAbortError(caught) && sequence === analysisSequenceRef.current) {
          setError(messageFrom(caught, "分析失败"));
        }
      })
      .finally(() => {
        if (sequence === analysisSequenceRef.current) {
          analysisControllerRef.current = null;
          setAnalysisPending(false);
        }
      });

    return () => controller.abort();
  }, [position]);

  useEffect(() => {
    if (!position || mode !== "analyze" || position.winner) {
      cancelSearch();
      return;
    }

    searchControllerRef.current?.abort();
    const controller = new AbortController();
    const sequence = ++searchSequenceRef.current;
    searchControllerRef.current = controller;
    setSearchResult(null);
    setSearchError(null);
    setSearchStatus("running");

    void streamSearchPosition(
      position.record,
      (snapshot) => {
        if (controller.signal.aborted || sequence !== searchSequenceRef.current) return;
        setSearchResult(snapshot);
        setSearchStatus(snapshot.complete ? "completed" : "running");
      },
      controller.signal,
    )
      .then(() => {
        if (!controller.signal.aborted && sequence === searchSequenceRef.current) {
          setSearchStatus("completed");
        }
      })
      .catch((caught) => {
        if (!isAbortError(caught) && sequence === searchSequenceRef.current) {
          setSearchError(messageFrom(caught, "搜索失败"));
          setSearchStatus("failed");
        }
      })
      .finally(() => {
        if (sequence === searchSequenceRef.current) searchControllerRef.current = null;
      });

    return () => controller.abort();
  }, [cancelSearch, mode, position]);

  useEffect(
    () => () => {
      positionSequenceRef.current += 1;
      analysisSequenceRef.current += 1;
      searchSequenceRef.current += 1;
      positionControllerRef.current?.abort();
      analysisControllerRef.current?.abort();
      searchControllerRef.current?.abort();
    },
    [],
  );

  const heatmapCandidates = useMemo<HeatmapCandidate[]>(() => {
    if (searchResult) {
      return searchResult.candidates.map((candidate) => ({
        point: candidate.point,
        weight: candidate.visitShare,
      }));
    }
    return (analysis?.candidates ?? []).map((candidate) => ({
      point: candidate.point,
      weight: candidate.weight,
      emphasis: candidate.tags.includes("wins_now")
        ? "win"
        : candidate.tags.includes("blocks_win")
          ? "block"
          : undefined,
    }));
  }, [analysis, searchResult]);

  if (!position) {
    return (
      <main className="loading-state">
        <span>ConnectPlay</span>
        {error && <span className="loading-error">{error}</span>}
      </main>
    );
  }

  const reset = (k = position.record.rules.k) => {
    setRedo([]);
    void load(emptyRecord(k));
  };

  const place = async (point: Point) => {
    if (pending || position.winner) return;
    const moved = await runPositionRequest(
      (signal) => makeMove(position.record, point, signal),
      "落子失败",
    );
    if (moved) setRedo([]);
  };

  const undo = async () => {
    const moves = position.record.moves;
    const point = moves.at(-1);
    if (!point || pending) return;
    const previous = await load({ ...position.record, moves: moves.slice(0, -1) });
    if (previous) setRedo((current) => [point, ...current]);
  };

  const redoMove = async () => {
    const point = redo[0];
    if (!point || pending) return;
    const next = await load({ ...position.record, moves: [...position.record.moves, point] });
    if (next) setRedo((current) => current.slice(1));
  };

  const exportRecord = () => {
    const blob = new Blob([JSON.stringify(position.record, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `connectplay-k${position.record.rules.k}-${position.ply}.json`;
    anchor.click();
    URL.revokeObjectURL(url);
  };

  const importRecord = async (file: File) => {
    try {
      const record = JSON.parse(await file.text()) as GameRecord;
      const imported = await load(record, "无法导入记录");
      if (imported) setRedo([]);
    } catch (caught) {
      setError(messageFrom(caught, "无法导入记录"));
    }
  };

  const evaluation = searchResult?.valueBlack ?? analysis?.valueBlack ?? 0;
  const topCandidates = searchResult?.candidates.slice(0, TOP_CANDIDATES) ?? [];

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand-block">
          <span className="brand-mark" aria-hidden="true" />
          <span className="brand-name">ConnectPlay</span>
        </div>

        <div className="segmented k-switch" aria-label="连子数">
          {K_VALUES.map((k) => (
            <button
              key={k}
              className={position.record.rules.k === k ? "is-active" : ""}
              onClick={() => reset(k)}
              disabled={pending}
              type="button"
            >
              {k}
            </button>
          ))}
        </div>

        <div className="segmented mode-switch" aria-label="工作模式">
          <button
            className={mode === "play" ? "is-active" : ""}
            onClick={() => setMode("play")}
            type="button"
          >
            对弈
          </button>
          <button
            className={mode === "analyze" ? "is-active" : ""}
            onClick={() => setMode("analyze")}
            type="button"
          >
            分析
          </button>
        </div>

        <div className={`turn-indicator ${position.winner ? "is-terminal" : ""}`}>
          <span className={`turn-stone ${position.winner ?? position.toMove}`} />
          <span>{statusText(position)}</span>
        </div>
      </header>

      <main className="workspace">
        <section className="board-stage" aria-label="无限棋盘">
          <BoardCanvas
            ref={boardRef}
            position={position}
            heatmapCandidates={heatmapCandidates}
            showHeatmap={mode === "analyze"}
            disabled={pending || position.winner !== null}
            onMove={(point) => void place(point)}
          />
          <div className="board-toolbar">
            <button type="button" onClick={() => void undo()} disabled={!position.ply || pending} title="撤销" aria-label="撤销">
              <Undo2 size={18} />
            </button>
            <button type="button" onClick={() => void redoMove()} disabled={!redo.length || pending} title="重做" aria-label="重做">
              <Redo2 size={18} />
            </button>
            <span className="toolbar-divider" />
            <button type="button" onClick={() => boardRef.current?.center()} title="居中" aria-label="棋盘居中">
              <LocateFixed size={18} />
            </button>
            <button type="button" onClick={() => reset()} disabled={pending} title="清空" aria-label="清空棋盘">
              <Trash2 size={18} />
            </button>
          </div>
        </section>

        <aside className="analysis-panel">
          <section className="panel-section position-section">
            <div className="section-heading">
              <h2>局面</h2>
              <span className="source-tag">规则判定</span>
            </div>
            <div className="position-summary">
              <div>
                <span className="metric-label">手数</span>
                <strong>{position.ply}</strong>
              </div>
              <div>
                <span className="metric-label">目标</span>
                <strong>{position.record.rules.k} 连</strong>
              </div>
              <div>
                <span className="metric-label">棋盘</span>
                <strong>无限</strong>
              </div>
            </div>
          </section>

          <section className="panel-section search-section">
            <div className="section-heading">
              <h2>MCTS 搜索</h2>
              <span className="source-tag">自动 MCTS</span>
            </div>
            <p className="analysis-disclaimer">有限候选前沿 / MCTS 估计 · 非证明</p>

            <div className="search-live" aria-label="自动搜索统计">
              <div>
                <span>累计模拟</span>
                <strong>{searchResult?.simulations.toLocaleString("zh-CN") ?? "—"}</strong>
              </div>
              <div>
                <span>并行树</span>
                <strong>{searchResult?.workers ?? "—"}</strong>
              </div>
              <div>
                <span>耗时</span>
                <strong>
                  {searchResult ? `${(searchResult.elapsedMs / 1000).toFixed(2)}s` : "—"}
                </strong>
              </div>
            </div>

            <div className={`search-status is-${searchStatus}`} role="status" aria-live="polite">
              {searchStatus === "idle" && (position.winner ? "终局" : "待机")}
              {searchStatus === "running" &&
                (searchResult
                  ? `持续计算 · ${searchResult.simulations.toLocaleString("zh-CN")} 次`
                  : "正在初始化搜索进程")}
              {searchStatus === "completed" && "当前自动预算已完成"}
              {searchStatus === "failed" && `失败 · ${searchError ?? "未知错误"}`}
            </div>

            <div className="evaluation-heading">
              <span>黑方价值</span>
              <span>{searchResult ? "MCTS" : analysisPending ? "快速评估中" : "快速评估"}</span>
            </div>
            <div className="evaluation-track" aria-label="黑白局势估计">
              <span style={{ left: `${Math.max(0, Math.min(100, (evaluation + 1) * 50))}%` }} />
            </div>
            <div className="evaluation-scale">
              <span>白</span>
              <span>{evaluation.toFixed(2)}</span>
              <span>黑</span>
            </div>

            <div className="candidate-heading">
              <span>Top-N 候选</span>
              <span>访问比例</span>
            </div>
            <div className="candidate-list" aria-label="MCTS Top-N 候选">
              {topCandidates.map((candidate, index) => (
                <button
                  key={`${candidate.point[0]}:${candidate.point[1]}`}
                  type="button"
                  disabled={pending || position.winner !== null}
                  onClick={() => void place(candidate.point)}
                  title={`访问 ${candidate.visits}，黑方价值 ${candidate.valueBlack.toFixed(2)}`}
                >
                  <span className="candidate-rank">{index + 1}</span>
                  <span className="candidate-coordinate">
                    {candidate.point[0]}, {candidate.point[1]}
                  </span>
                  <span className="candidate-visits">{candidate.visits} 访</span>
                  <span className="candidate-weight">
                    {(candidate.visitShare * 100).toFixed(1)}%
                  </span>
                </button>
              ))}
              {!topCandidates.length && <div className="candidate-empty">暂无 MCTS 候选</div>}
            </div>
          </section>

          <section className="panel-section record-section">
            <div className="section-heading">
              <h2>记录</h2>
              <span className="record-version">rules-v1</span>
            </div>
            <div className="record-actions">
              <button type="button" onClick={() => importRef.current?.click()}>
                <Upload size={16} />
                导入
              </button>
              <button type="button" onClick={exportRecord}>
                <Download size={16} />
                导出
              </button>
              <input
                ref={importRef}
                type="file"
                accept="application/json,.json"
                hidden
                onChange={(event) => {
                  const file = event.target.files?.[0];
                  if (file) void importRecord(file);
                  event.target.value = "";
                }}
              />
            </div>
          </section>
        </aside>
      </main>

      {error && (
        <div className="error-toast" role="alert">
          <span>{error}</span>
          <button type="button" onClick={() => setError(null)} aria-label="关闭错误">
            <X size={15} />
          </button>
        </div>
      )}
    </div>
  );
}
