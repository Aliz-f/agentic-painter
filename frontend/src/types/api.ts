// Wire DTOs for the four REST endpoints implemented in Phase 12.4.1–2.
import type { RunStatus } from "./studio.ts";

export interface HealthDto { status: "ok"; model_configured: boolean }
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
