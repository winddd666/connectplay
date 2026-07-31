export type Point = [number, number];

export interface GameRecord {
  rules: {
    version: "rules-v1";
    k: number;
  };
  moves: Point[];
}

export type PlayerName = "black" | "white";
export type Outcome = "ongoing" | "black_win" | "white_win";

export interface PositionPayload {
  record: GameRecord;
  black: Point[];
  white: Point[];
  ply: number;
  toMove: PlayerName;
  outcome: Outcome;
  winner: PlayerName | null;
  winningRun: Point[];
}

export interface CandidateAnalysis {
  point: Point;
  score: number;
  weight: number;
  tags: Array<"wins_now" | "blocks_win" | "develops">;
}

export interface AnalysisPayload {
  source: "heuristic-v1";
  valueBlack: number;
  candidates: CandidateAnalysis[];
}

export interface SearchRequest {
  record: GameRecord;
  simulations: 256 | 512 | 1024 | 2048;
  workers: 1 | 2 | 4;
  seed: number;
}

export interface SearchCandidate {
  point: Point;
  visits: number;
  visitShare: number;
  valueBlack: number;
  prior: number;
}

export interface SearchPayload {
  source: "mcts-root-parallel-v1";
  rulesVersion: "rules-v1";
  simulations: number;
  workers: number;
  elapsedMs: number;
  valueBlack: number;
  candidates: SearchCandidate[];
}

export interface AutoSearchPayload extends SearchPayload {
  complete: boolean;
}
