import {
  forwardRef,
  useEffect,
  useImperativeHandle,
  useRef,
  useState,
} from "react";
import type { AnalysisPayload, Point, PositionPayload } from "./types";

export interface BoardHandle {
  center: () => void;
}

interface BoardCanvasProps {
  position: PositionPayload;
  analysis: AnalysisPayload | null;
  showHeatmap: boolean;
  disabled: boolean;
  onMove: (point: Point) => void;
}

interface Viewport {
  originX: number;
  originY: number;
  scale: number;
}

interface DragState {
  pointerId: number;
  startX: number;
  startY: number;
  originX: number;
  originY: number;
  moved: boolean;
}

const MIN_SCALE = 18;
const MAX_SCALE = 72;

function pointKey([x, y]: Point): string {
  return `${x}:${y}`;
}

export const BoardCanvas = forwardRef<BoardHandle, BoardCanvasProps>(function BoardCanvas(
  { position, analysis, showHeatmap, disabled, onMove },
  ref,
) {
  const wrapperRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const dragRef = useRef<DragState | null>(null);
  const [size, setSize] = useState({ width: 1, height: 1 });
  const [viewport, setViewport] = useState<Viewport>({ originX: 0, originY: 0, scale: 38 });
  const [hover, setHover] = useState<Point | null>(null);
  const initializedRef = useRef(false);

  const center = () => {
    setViewport((current) => ({
      ...current,
      originX: size.width / 2,
      originY: size.height / 2,
    }));
  };

  useImperativeHandle(ref, () => ({ center }), [size.width, size.height]);

  useEffect(() => {
    const wrapper = wrapperRef.current;
    if (!wrapper) return;
    const observer = new ResizeObserver(([entry]) => {
      const { width, height } = entry.contentRect;
      setSize({ width, height });
      if (!initializedRef.current && width > 1 && height > 1) {
        initializedRef.current = true;
        setViewport((current) => ({
          ...current,
          originX: width / 2,
          originY: height / 2,
        }));
      }
    });
    observer.observe(wrapper);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.max(1, Math.floor(size.width * dpr));
    canvas.height = Math.max(1, Math.floor(size.height * dpr));
    canvas.style.width = `${size.width}px`;
    canvas.style.height = `${size.height}px`;

    const context = canvas.getContext("2d");
    if (!context) return;
    context.setTransform(dpr, 0, 0, dpr, 0, 0);
    context.clearRect(0, 0, size.width, size.height);
    context.fillStyle = "#f5f6f2";
    context.fillRect(0, 0, size.width, size.height);

    const { originX, originY, scale } = viewport;
    const minX = Math.floor(-originX / scale) - 1;
    const maxX = Math.ceil((size.width - originX) / scale) + 1;
    const minY = Math.floor((originY - size.height) / scale) - 1;
    const maxY = Math.ceil(originY / scale) + 1;

    context.lineWidth = 1;
    for (let x = minX; x <= maxX; x += 1) {
      const screenX = originX + x * scale;
      context.strokeStyle = x === 0 ? "#9ba19a" : "#d8dbd5";
      context.beginPath();
      context.moveTo(Math.round(screenX) + 0.5, 0);
      context.lineTo(Math.round(screenX) + 0.5, size.height);
      context.stroke();
    }
    for (let y = minY; y <= maxY; y += 1) {
      const screenY = originY - y * scale;
      context.strokeStyle = y === 0 ? "#9ba19a" : "#d8dbd5";
      context.beginPath();
      context.moveTo(0, Math.round(screenY) + 0.5);
      context.lineTo(size.width, Math.round(screenY) + 0.5);
      context.stroke();
    }

    if (scale >= 30) {
      context.fillStyle = "#888f87";
      context.font = "11px ui-monospace, SFMono-Regular, Consolas, monospace";
      context.textAlign = "center";
      for (let x = minX; x <= maxX; x += 1) {
        if (x !== 0 && x % 5 === 0) {
          context.fillText(String(x), originX + x * scale, originY + 16);
        }
      }
      context.textAlign = "right";
      for (let y = minY; y <= maxY; y += 1) {
        if (y !== 0 && y % 5 === 0) {
          context.fillText(String(y), originX - 7, originY - y * scale + 4);
        }
      }
    }

    if (showHeatmap && analysis?.candidates.length) {
      const maximum = Math.max(...analysis.candidates.map((candidate) => candidate.weight));
      analysis.candidates.forEach((candidate, index) => {
        const [x, y] = candidate.point;
        const ratio = maximum > 0 ? candidate.weight / maximum : 0;
        const radius = Math.max(7, scale * (0.2 + ratio * 0.18));
        const isWin = candidate.tags.includes("wins_now");
        const isBlock = candidate.tags.includes("blocks_win");
        context.beginPath();
        context.arc(originX + x * scale, originY - y * scale, radius, 0, Math.PI * 2);
        context.fillStyle = isWin
          ? `rgba(31, 149, 104, ${0.16 + ratio * 0.32})`
          : isBlock
            ? `rgba(218, 152, 44, ${0.14 + ratio * 0.3})`
            : `rgba(228, 92, 69, ${0.1 + ratio * 0.25})`;
        context.fill();
        if (index < 5 && scale >= 30) {
          context.fillStyle = "#39403a";
          context.font = "600 10px ui-monospace, SFMono-Regular, Consolas, monospace";
          context.textAlign = "center";
          context.fillText(String(index + 1), originX + x * scale, originY - y * scale + 3.5);
        }
      });
    }

    const occupied = new Set([...position.black, ...position.white].map(pointKey));
    if (hover && !disabled && !occupied.has(pointKey(hover))) {
      const [x, y] = hover;
      context.beginPath();
      context.arc(originX + x * scale, originY - y * scale, scale * 0.37, 0, Math.PI * 2);
      context.fillStyle = position.toMove === "black" ? "rgba(29, 32, 30, 0.20)" : "rgba(255, 255, 255, 0.72)";
      context.fill();
      context.strokeStyle = "rgba(57, 63, 59, 0.28)";
      context.stroke();
    }

    const winning = new Set(position.winningRun.map(pointKey));
    const drawStone = (point: Point, color: "black" | "white") => {
      const [x, y] = point;
      const screenX = originX + x * scale;
      const screenY = originY - y * scale;
      const radius = Math.max(6, scale * 0.4);
      context.beginPath();
      context.arc(screenX, screenY, radius, 0, Math.PI * 2);
      if (color === "black") {
        const gradient = context.createRadialGradient(
          screenX - radius * 0.35,
          screenY - radius * 0.42,
          radius * 0.08,
          screenX,
          screenY,
          radius,
        );
        gradient.addColorStop(0, "#555b56");
        gradient.addColorStop(1, "#171a18");
        context.fillStyle = gradient;
        context.strokeStyle = "#0e100f";
      } else {
        const gradient = context.createRadialGradient(
          screenX - radius * 0.35,
          screenY - radius * 0.42,
          radius * 0.08,
          screenX,
          screenY,
          radius,
        );
        gradient.addColorStop(0, "#ffffff");
        gradient.addColorStop(1, "#d8dbd6");
        context.fillStyle = gradient;
        context.strokeStyle = "#7d847e";
      }
      context.lineWidth = Math.max(1, scale * 0.045);
      context.fill();
      context.stroke();

      if (winning.has(pointKey(point))) {
        context.beginPath();
        context.arc(screenX, screenY, radius + 3, 0, Math.PI * 2);
        context.lineWidth = 3;
        context.strokeStyle = "#1f9568";
        context.stroke();
      }
    };

    position.black.forEach((point) => drawStone(point, "black"));
    position.white.forEach((point) => drawStone(point, "white"));

    const lastMove = position.record.moves.at(-1);
    if (lastMove) {
      const [x, y] = lastMove;
      context.beginPath();
      context.arc(originX + x * scale, originY - y * scale, Math.max(2.4, scale * 0.07), 0, Math.PI * 2);
      context.fillStyle = "#e45c45";
      context.fill();
    }
  }, [analysis, disabled, hover, position, showHeatmap, size, viewport]);

  const localPoint = (event: React.PointerEvent<HTMLCanvasElement>) => {
    const bounds = event.currentTarget.getBoundingClientRect();
    return { x: event.clientX - bounds.left, y: event.clientY - bounds.top };
  };

  const worldPoint = (x: number, y: number): Point => [
    Math.round((x - viewport.originX) / viewport.scale),
    Math.round((viewport.originY - y) / viewport.scale),
  ];

  return (
    <div className="board-wrap" ref={wrapperRef}>
      <canvas
        ref={canvasRef}
        className={disabled ? "board-canvas is-disabled" : "board-canvas"}
        onPointerDown={(event) => {
          const local = localPoint(event);
          event.currentTarget.setPointerCapture(event.pointerId);
          dragRef.current = {
            pointerId: event.pointerId,
            startX: local.x,
            startY: local.y,
            originX: viewport.originX,
            originY: viewport.originY,
            moved: false,
          };
        }}
        onPointerMove={(event) => {
          const local = localPoint(event);
          const drag = dragRef.current;
          if (drag?.pointerId === event.pointerId) {
            const dx = local.x - drag.startX;
            const dy = local.y - drag.startY;
            if (Math.hypot(dx, dy) > 4) drag.moved = true;
            if (drag.moved) {
              setViewport((current) => ({
                ...current,
                originX: drag.originX + dx,
                originY: drag.originY + dy,
              }));
            }
          }
          setHover(worldPoint(local.x, local.y));
        }}
        onPointerUp={(event) => {
          const local = localPoint(event);
          const drag = dragRef.current;
          dragRef.current = null;
          if (drag && !drag.moved && !disabled) onMove(worldPoint(local.x, local.y));
        }}
        onPointerLeave={() => setHover(null)}
        onWheel={(event) => {
          event.preventDefault();
          const bounds = event.currentTarget.getBoundingClientRect();
          const mouseX = event.clientX - bounds.left;
          const mouseY = event.clientY - bounds.top;
          const worldX = (mouseX - viewport.originX) / viewport.scale;
          const worldY = (viewport.originY - mouseY) / viewport.scale;
          const nextScale = Math.min(
            MAX_SCALE,
            Math.max(MIN_SCALE, viewport.scale * Math.exp(-event.deltaY * 0.0012)),
          );
          setViewport({
            scale: nextScale,
            originX: mouseX - worldX * nextScale,
            originY: mouseY + worldY * nextScale,
          });
        }}
      />
      <div className="coordinate-readout">
        {hover ? `${hover[0]}, ${hover[1]}` : "0, 0"}
      </div>
    </div>
  );
});
