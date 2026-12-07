import type { HealthDto, HistoryDto, RunDetailDto, RunRowDto, StartRunDto } from "../types/api.ts";
import type { HealthState, HistoryResponse, HistoryRun, RunStatus } from "../types/studio.ts";
import { executionConfigError, protocolError } from "./apiClient.ts";

const states: readonly RunStatus[] = ["queued", "running", "completed", "failed", "interrupted"];
export const isRunId = (id: unknown): id is string => typeof id === "string" && /^[a-f0-9]{32}$/.test(id);
export const isActive = (run: { status: RunStatus }) => run.status === "queued" || run.status === "running";

function object(value: unknown): Record<string, unknown> {
  if (typeof value !== "object" || value === null || Array.isArray(value)) throw protocolError();
  return value as Record<string, unknown>;
}
function string(value: unknown): string {
  if (typeof value !== "string") throw protocolError();
  return value;
}
function nullable(value: unknown): string | null {
  return value === null ? null : string(value);
}
function timestamp(value: unknown): string {
  const s = string(value);
  if (!Number.isFinite(Date.parse(s))) throw protocolError();
  return s;
}
function nullableTimestamp(value: unknown): string | null {
  return value === null ? null : timestamp(value);
}
function integer(value: unknown, min: number, max: number): number {
  if (typeof value !== "number" || !Number.isSafeInteger(value) || value < min || value > max) throw protocolError();
  return value;
}
function status(value: unknown): RunStatus {
  if (!states.includes(value as RunStatus)) throw protocolError();
  return value as RunStatus;
}
export function decodeHealth(value: unknown): HealthDto {
  const r = object(value);
  if (r.status !== "ok" || typeof r.model_configured !== "boolean") throw protocolError();
  if(r.configuration_error!==undefined && (!executionConfigError(r.configuration_error)||r.model_configured))throw protocolError();
  return { status: "ok", model_configured: r.model_configured,
    ...(executionConfigError(r.configuration_error)?{configuration_error:r.configuration_error}:{}) };
}
export function decodeStart(value: unknown): StartRunDto {
  const r = object(value);
  if (!isRunId(r.run_id) || r.status !== "queued" || r.max_rounds !== 30) throw protocolError();
  return { run_id: r.run_id, status: "queued", max_rounds: 30 };
}
export function decodeRunRow(value: unknown): RunRowDto {
  const r = object(value);
  if (!isRunId(r.id)) throw protocolError();
  return {
    id: r.id, subject: string(r.subject), style: string(r.style), status: status(r.status),
    created_at: timestamp(r.created_at), started_at: nullableTimestamp(r.started_at),
    finished_at: nullableTimestamp(r.finished_at), stop_reason: nullable(r.stop_reason), error: nullable(r.error),
  };
}
export function decodeDetail(value: unknown): RunDetailDto {
  return { ...decodeRunRow(value), summary: object(object(value).summary) };
}
export function decodeHistory(value: unknown): HistoryDto {
  const r = object(value);
  const limit = integer(r.limit, 1, 100), offset = integer(r.offset, 0, Number.MAX_SAFE_INTEGER);
  if (!Array.isArray(r.items) || r.items.length > limit) throw protocolError();
  const items = r.items.map(decodeRunRow);
  if (new Set(items.map(item => item.id)).size !== items.length) throw protocolError();
  return { items, limit, offset };
}

export function mapHealth(dto: HealthDto): HealthState {
  return { server: "connected", modelConfigured: dto.model_configured,
    ...(dto.configuration_error?{configurationError:dto.configuration_error}:{}) };
}
export function stopReasonLabel(reason: string | null): string | null {
  if (reason === null) return null;
  const labels: Record<string, string> = {
    critic_approved: "Critic approved", max_rounds: "Round cap reached (not approval)",
    process_restart: "Process restart", artifact_integrity: "Artifact integrity failure",
    execution_error: "Execution error", shutdown: "Server shutdown",
    cancelled: "Canceled by server shutdown or interruption", cancelled_by_user: "Cancelled by user", reservation_abandoned: "Reservation abandoned",
    timeout: "Run time limit reached", provider_timeout: "Provider request timed out",
    model_call_limit: "Model request limit reached", painter_request_timeout: "Painter request timed out",
    critic_request_timeout: "Critic request timed out", painter_turn_timeout: "Painter turn timed out",
    critic_turn_timeout: "Critic turn timed out",
    provider_connection: "Provider connection failed — check VPN, DNS and TLS",
    provider_authentication: "Provider authentication or permission failed",
    provider_rate_limit: "Provider rate or capacity limit",
    provider_unavailable: "Provider service unavailable",
    provider_request_rejected: "Provider rejected the request",
    provider_server_error: "Provider server error",
  };
  return Object.prototype.hasOwnProperty.call(labels, reason) ? labels[reason] :
    /^[a-zA-Z][a-zA-Z0-9_]{0,79}$/.test(reason) ? `Recorded reason: ${reason}` : "Other recorded stop reason";
}
export function mapRunRow(dto: RunRowDto): HistoryRun {
  return {
    id: dto.id, subject: dto.subject, status: dto.status, createdAt: dto.created_at,
    stopReason: stopReasonLabel(dto.stop_reason),
    roundLabel: "", // List endpoint does not include counts.
  };
}
export interface RunDetail extends HistoryRun {
  startedAt: string | null;
  finishedAt: string | null;
  stopReasonCode: string | null;
  hasRecordedError: boolean;
  roundsReviewed: number | null;
  integrityFailed: boolean;
  affectedRounds: number[];
}
export function mapDetail(dto: RunDetailDto): RunDetail {
  const count = dto.summary.rounds_completed;
  const roundsReviewed = typeof count === "number" && Number.isInteger(count) && count >= 0 && count <= 30 ? count : null;
  const integrity = dto.summary.artifact_integrity;
  const integrityFailed = typeof integrity === "object" && integrity !== null &&
    "status" in integrity && integrity.status === "failed";
  const affected = integrityFailed && "affected_rounds" in integrity && Array.isArray(integrity.affected_rounds)
    ? integrity.affected_rounds.filter((n): n is number => typeof n === "number" && Number.isInteger(n) && n >= 1 && n <= 30)
    : [];
  return {
    ...mapRunRow(dto), startedAt: dto.started_at, finishedAt: dto.finished_at,
    stopReasonCode: dto.stop_reason, hasRecordedError: dto.error !== null, roundsReviewed, integrityFailed, affectedRounds: [...new Set(affected)],
    roundLabel: roundsReviewed === null ? "" : `${roundsReviewed} reviewed round${roundsReviewed === 1 ? "" : "s"}`,
  };
}
export function mapHistory(dto: HistoryDto): HistoryResponse {
  return { items: dto.items.map(mapRunRow), limit: dto.limit, offset: dto.offset };
}
// Offset tracks server rows consumed, not the deduplicated array length.
export function mergeHistory(current: HistoryRun[], page: HistoryResponse, replace: boolean) {
  const items = new Map((replace ? [] : current).map(run => [run.id, run]));
  for (const run of page.items) items.set(run.id, run);
  return { items: [...items.values()], nextOffset: page.offset + page.items.length, hasMore: page.items.length === page.limit };
}
