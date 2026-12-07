// Wire DTOs for the four REST endpoints implemented in Phase 12.4.1–2.
import type { RunStatus } from "./studio.ts";

export interface HealthDto { status: "ok"; model_configured: boolean; configuration_error?: string }
export interface StartRunDto { run_id: string; status: "queued"; max_rounds: 30 }
export interface RunRowDto {
  id: string;
  subject: string;
  style: string;
  status: RunStatus;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  stop_reason: string | null;
  error: string | null;
}
export interface RunDetailDto extends RunRowDto { summary: Record<string, unknown> }
export interface HistoryDto { items: RunRowDto[]; limit: number; offset: number }

export type SavedRoundStatus = "pending" | "snapshot_saved" | "reviewed" | "incomplete" | "error";
export interface CriticReviewDto {
  round_number: number;
  score: number | null;
  decision: "STOP" | "CONTINUE";
  strengths: string[];
  issues: string[];
  suggestions: string[];
  rationale: string;
  image_sha256: string;
}
export interface RoundDto {
  run_id: string;
  round_number: number;
  status: SavedRoundStatus;
  image_path: string | null;
  image_sha256: string | null;
  image_url: string | null;
  painter_summary: string | null;
  painter_metrics: Record<string, unknown> | null;
  review_path: string | null;
  review_sha256: string | null;
  critic_feedback: CriticReviewDto | null;
  critic_score: number | null;
  duration_ms: number | null;
}
