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
