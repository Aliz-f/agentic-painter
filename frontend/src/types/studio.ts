export type RunStatus = "queued" | "running" | "completed" | "failed" | "interrupted";
export type RoundStatus = "pending" | "snapshot_saved" | "reviewed" | "error";
export type Agent = "painter" | "critic" | "system";

export interface HealthState {
  server: "connected" | "checking" | "disconnected";
  modelConfigured: boolean;
  configurationError?: string;
}

export interface RunSummary {
  id: string;
  subject: string;
  description?: string;
  status: RunStatus;
  roundLabel: string;
}

export interface HistoryRun extends RunSummary {
  createdAt: string;
  stopReason: string | null;
}

export interface HistoryResponse {
  items: HistoryRun[];
  limit: number;
  offset: number;
}

export interface HistoryQuery {
  limit: number;
  offset: number;
}

export interface StartRunRequest {
  subject: string;
}

export type CriticDecision = "STOP" | "CONTINUE";

export interface CriticFeedback {
  score: number | null;
  decision: CriticDecision;
  strengths: string[];
  issues: string[];
  suggestions: string[];
  rationale: string;
}
