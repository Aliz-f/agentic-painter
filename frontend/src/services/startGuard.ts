import type { HealthState } from "../types/studio.ts";

// Persist only a boolean recovery marker, never the subject, API data or credentials.
// If browser storage is unavailable, the in-memory guard still applies for this session.
const KEY = "agentic-painter:unconfirmed-start";
type MarkerStorage = Pick<Storage, "getItem" | "setItem" | "removeItem">;
export function readStartMarker(storage?: MarkerStorage): boolean {
  try { return storage?.getItem(KEY) === "1"; } catch { return false; }
}
export function writeStartMarker(storage: MarkerStorage | undefined, uncertain: boolean): void {
  try {
    if (uncertain) storage?.setItem(KEY, "1");
    else storage?.removeItem(KEY);
  } catch { /* Browser storage may be disabled. */ }
}
export function canStartRun(health: HealthState, historyReady: boolean, active: boolean, starting: boolean, uncertain: boolean): boolean {
  return health.server === "connected" && health.modelConfigured && historyReady && !active && !starting && !uncertain;
}
