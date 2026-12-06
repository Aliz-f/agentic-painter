import type { RoundDto, CriticReviewDto, SavedRoundStatus } from "../types/api.ts";
import type { CriticFeedback } from "../types/studio.ts";
import { protocolError } from "./apiClient.ts";
import { isRunId } from "./apiMappers.ts";

const states: readonly SavedRoundStatus[] = ["pending", "snapshot_saved", "reviewed", "incomplete", "error"];
export const isRoundNumber = (n: unknown): n is number => typeof n === "number" && Number.isInteger(n) && n >= 1 && n <= 30;
const obj = (value: unknown): Record<string, unknown> => {
  if (typeof value !== "object" || value === null || Array.isArray(value)) throw protocolError();
  return value as Record<string, unknown>;
};
const str = (v: unknown): string => {
  if (typeof v !== "string") throw protocolError();
  return v;
};
const nullableStr = (v: unknown): string | null => v === null ? null : str(v);
const digest = (v: unknown): string => {
  const s = str(v);
  if (!/^[a-f0-9]{64}$/.test(s)) throw protocolError();
  return s;
};
const nullableDigest = (v: unknown) => v === null ? null : digest(v);
const score = (v: unknown): number => {
  if (typeof v !== "number" || !Number.isFinite(v) || v < 0 || v > 10) throw protocolError();
  return v;
};
const strings = (v: unknown): string[] => {
  if (!Array.isArray(v)) throw protocolError();
  return v.map(str);
};
export const roundImagePath = (id: string, n: number) => `/api/v1/runs/${id}/rounds/${n}/image`;

function decodeReview(value: unknown): CriticReviewDto {
  const r = obj(value);
  if (!isRoundNumber(r.round_number) || (r.decision !== "STOP" && r.decision !== "CONTINUE")) throw protocolError();
  return { round_number: r.round_number, decision: r.decision, score: r.score === null ? null : score(r.score),
    strengths: strings(r.strengths), issues: strings(r.issues), suggestions: strings(r.suggestions),
    rationale: str(r.rationale), image_sha256: digest(r.image_sha256) };
}
export function decodeRound(value: unknown): RoundDto {
  const r = obj(value);
  if (!isRunId(r.run_id) || !isRoundNumber(r.round_number) || !states.includes(r.status as SavedRoundStatus)) throw protocolError();
  const status = r.status as SavedRoundStatus;
  const imagePath = nullableStr(r.image_path), imageHash = nullableDigest(r.image_sha256);
  const reviewPath = nullableStr(r.review_path), reviewHash = nullableDigest(r.review_sha256);
  const url = nullableStr(r.image_url), feedback = r.critic_feedback === null ? null : decodeReview(r.critic_feedback);
  const criticScore = r.critic_score === null ? null : score(r.critic_score);
  const duration = r.duration_ms;
  if (duration !== null && (typeof duration !== "number" || !Number.isSafeInteger(duration) || duration < 0)) throw protocolError();
  const expectedName = String(r.round_number).padStart(3, "0");
  if ((imagePath === null) !== (imageHash === null) || (reviewPath === null) !== (reviewHash === null) ||
      (imagePath !== null && imagePath !== `round_${expectedName}.png`) ||
      (reviewPath !== null && reviewPath !== `review_${expectedName}.json`) ||
      url !== (imagePath !== null && status !== "error" ? roundImagePath(r.run_id,r.round_number) : null)) throw protocolError();
  if (feedback !== null && (feedback.round_number !== r.round_number || feedback.image_sha256 !== imageHash ||
      feedback.score !== criticScore || reviewPath === null)) throw protocolError();
  if ((feedback === null && criticScore !== null) || (feedback === null) !== (reviewPath === null)) throw protocolError();
  if (status === "reviewed" && (feedback === null || url === null)) throw protocolError();
  if (status === "snapshot_saved" && (url === null || feedback !== null)) throw protocolError();
  if (status === "pending" && (imagePath !== null || feedback !== null)) throw protocolError();
  if (status === "incomplete" && feedback !== null) throw protocolError();
  return { run_id: r.run_id, round_number: r.round_number, status, image_path: imagePath, image_sha256: imageHash,
    image_url: url, painter_summary: nullableStr(r.painter_summary),
    painter_metrics: r.painter_metrics === null ? null : obj(r.painter_metrics),
    review_path: reviewPath, review_sha256: reviewHash, critic_feedback: feedback, critic_score: criticScore, duration_ms: duration };
}
export function decodeRounds(value: unknown): RoundDto[] {
  if (!Array.isArray(value) || value.length > 30) throw protocolError();
  const rows = value.map(decodeRound);
  if (rows.some((row,i) => i > 0 && row.round_number <= rows[i-1].round_number)) throw protocolError();
  return rows;
}

export interface SavedRound {
  runId: string;
  number: number;
  status: SavedRoundStatus;
  imageUrl: string | null;
  imageSha256: string | null;
  reviewSha256: string | null;
  feedback: CriticFeedback | null;
  painterSummary: string | null;
  durationMs: number | null;
}
export function mapRound(dto: RoundDto): SavedRound {
  const r = dto.critic_feedback;
  // Metadata for a flagged artifact can still contain its historical review; never present it as valid.
  return { runId: dto.run_id, number: dto.round_number, status: dto.status,
    imageUrl: dto.status === "error" ? null : dto.image_url, imageSha256: dto.image_sha256,
    reviewSha256: dto.review_sha256, painterSummary: dto.painter_summary, durationMs: dto.duration_ms,
    feedback: dto.status === "reviewed" && r ? { score: r.score, decision: r.decision,
      strengths: r.strengths, issues: r.issues, suggestions: r.suggestions, rationale: r.rationale } : null };
}
export function chooseRound(rounds: SavedRound[], manual: number | null): number | null {
  // Retain a selected historical identity even when a refresh no longer returns it.
  if (manual !== null) return manual;
  return [...rounds].reverse().find(r => r.imageUrl !== null && r.status !== "error")?.number ??
    rounds[rounds.length - 1]?.number ?? null;
}
export function roundLabel(r: SavedRound): string {
  if (r.status === "error") return "Artifact unavailable";
  if (r.feedback) return `${r.feedback.score === null ? "Not scored" : r.feedback.score + "/10"} · ${r.feedback.decision}`;
  if (r.status === "incomplete") return r.imageUrl ? "Saved · incomplete" : "Incomplete · no image";
  if (r.status === "snapshot_saved") return "Saved · review pending";
  return "Pending";
}

// A run-level integrity report can be newer than an independently fetched round list.
export function excludeAffected(rounds: SavedRound[], affected: readonly number[]): SavedRound[] {
  return rounds.map(r => affected.includes(r.number) ? { ...r, status: "error", imageUrl: null, feedback: null } : r);
}
export function sameRoundSnapshot(listed: SavedRound, detail: SavedRound): boolean {
  return listed.runId === detail.runId && listed.number === detail.number &&
    listed.status === detail.status && listed.imageUrl === detail.imageUrl &&
    listed.imageSha256 === detail.imageSha256 && listed.reviewSha256 === detail.reviewSha256;
}
