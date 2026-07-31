import {
  Download,
  LocateFixed,
  Redo2,
  Trash2,
  Undo2,
  Upload,
  X,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { analyzePosition, inspectPosition, makeMove } from "./api";
import { BoardCanvas, type BoardHandle } from "./BoardCanvas";
import type { AnalysisPayload, GameRecord, Point, PositionPayload } from "./types";

const K_VALUES = [4, 5, 6, 7] as const;

function emptyRecord(k: number): GameRecord {
  return { rules: { version: "rules-v1", k }, moves: [] };
}

function statusText(position: PositionPayload): string {
  if (position.winner === "black") return "黑方胜";
  if (position.winner === "white") return "白方胜";
  return position.toMove === "black" ? "黑方落子" : "白方落子";
}

function candidateTag(tags: string[]): string {
  if (tags.includes("wins_now")) return "制胜";
  if (tags.includes("blocks_win")) return "必防";
  if (tags.includes("develops")) return "发展";
  return "候选";
}

export default function App() {
  const boardRef = useRef<BoardHandle>(null);
  const importRef = useRef<HTMLInputElement>(null);
  const [position, setPosition] = useState<PositionPayload | null>(null);
  const [analysis, setAnalysis] = useState<AnalysisPayload | null>(null);
  const [analysisPending, setAnalysisPending] = useState(false);
  const [redo, setRedo] = useState<Point[]>([]);
  const [pending, setPending] = useState(false);
  const [mode, setMode] = useState<"play" | "analyze">("play");
  const [error, setError] = useState<string | null>(null);

  const load = async (record: GameRecord) => {
    setPending(true);
    setAnalysis(null);
    setError(null);
    try {
      setPosition(await inspectPosition(record));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "无法读取局面");
    } finally {
      setPending(false);
    }
  };

  useEffect(() => {
    void load(emptyRecord(5));
  }, []);

  useEffect(() => {
    if (!position) return;
    let current = true;
    setAnalysisPending(true);
    void analyzePosition(position.record)
      .then((result) => {
        if (current) setAnalysis(result);
      })
      .catch((caught) => {
        if (current) setError(caught instanceof Error ? caught.message : "分析失败");
      })
      .finally(() => {
        if (current) setAnalysisPending(false);
      });
    return () => {
      current = false;
    };
  }, [position]);

  if (!position) {
    return <main className="loading-state">ConnectPlay</main>;
  }

  const reset = (k = position.record.rules.k) => {
    setRedo([]);
    void load(emptyRecord(k));
  };

  const place = async (point: Point) => {
    if (pending || position.winner) return;
    setPending(true);
    setError(null);
    try {
      setPosition(await makeMove(position.record, point));
      setRedo([]);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "落子失败");
    } finally {
      setPending(false);
    }
  };

  const undo = () => {
    const moves = position.record.moves;
    const point = moves.at(-1);
    if (!point || pending) return;
    setRedo((current) => [point, ...current]);
    void load({ ...position.record, moves: moves.slice(0, -1) });
  };

  const redoMove = () => {
    const [point, ...remaining] = redo;
    if (!point || pending) return;
    setRedo(remaining);
    void load({ ...position.record, moves: [...position.record.moves, point] });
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
      setRedo([]);
      await load(record);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "无法导入记录");
    }
  };

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand-block">
          <span className="brand-mark" aria-hidden="true" />
          <span className="brand-name">ConnectPlay</span>
        </div>

        <div className="segmented" aria-label="连子数">
          {K_VALUES.map((k) => (
            <button
              key={k}
              className={position.record.rules.k === k ? "is-active" : ""}
              onClick={() => reset(k)}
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
            analysis={analysis}
            showHeatmap={mode === "analyze"}
            disabled={pending || position.winner !== null}
            onMove={(point) => void place(point)}
          />
          <div className="board-toolbar">
            <button type="button" onClick={undo} disabled={!position.ply || pending} title="撤销" aria-label="撤销">
              <Undo2 size={18} />
            </button>
            <button type="button" onClick={redoMove} disabled={!redo.length || pending} title="重做" aria-label="重做">
              <Redo2 size={18} />
            </button>
            <span className="toolbar-divider" />
            <button type="button" onClick={() => boardRef.current?.center()} title="居中" aria-label="棋盘居中">
              <LocateFixed size={18} />
            </button>
            <button type="button" onClick={() => reset()} title="清空" aria-label="清空棋盘">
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

          <section className="panel-section evaluation-section">
            <div className="section-heading">
              <h2>评估</h2>
              <span className={analysisPending ? "source-tag is-muted" : "source-tag"}>
                {analysisPending ? "计算中" : "启发式 v1"}
              </span>
            </div>
            <div className="evaluation-track" aria-label="黑白局势启发式评估">
              <span style={{ left: `${((analysis?.valueBlack ?? 0) + 1) * 50}%` }} />
            </div>
            <div className="evaluation-scale">
              <span>白</span>
              <span>{analysis ? analysis.valueBlack.toFixed(2) : "0.00"}</span>
              <span>黑</span>
            </div>
            <div className="candidate-list">
              {analysis?.candidates.slice(0, 6).map((candidate, index) => (
                <button
                  key={`${candidate.point[0]}:${candidate.point[1]}`}
                  type="button"
                  disabled={pending || position.winner !== null}
                  onClick={() => void place(candidate.point)}
                >
                  <span className="candidate-rank">{index + 1}</span>
                  <span className="candidate-coordinate">
                    {candidate.point[0]}, {candidate.point[1]}
                  </span>
                  <span className={`candidate-tag ${candidate.tags[0] ?? "candidate"}`}>
                    {candidateTag(candidate.tags)}
                  </span>
                  <span className="candidate-weight">
                    {(candidate.weight * 100).toFixed(0)}%
                  </span>
                </button>
              ))}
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
