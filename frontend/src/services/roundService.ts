import { ApiError, createApiClient, protocolError } from "./apiClient.ts";
import { isRunId } from "./apiMappers.ts";
import { decodeRound, decodeRounds, isRoundNumber, mapRound, roundImagePath } from "./roundMappers.ts";
import type { SavedRound } from "./roundMappers.ts";

function roundPath(id: string, n?: number) {
  if (!isRunId(id) || (n !== undefined && !isRoundNumber(n))) throw new ApiError("input", "Invalid run or round identifier.");
  return `/api/v1/runs/${id}/rounds${n === undefined ? "" : `/${n}`}`;
}
export async function verifyPng(bytes: ArrayBuffer, expectedHash: string): Promise<Blob> {
  const a = new Uint8Array(bytes);
  const signature = [137,80,78,71,13,10,26,10];
  if (a.length < 33 || signature.some((v,i) => a[i] !== v)) throw protocolError();
  const view = new DataView(bytes);
  // PNG signature and first IHDR: exact assignment dimensions, 8-bit RGB.
  if (view.getUint32(8) !== 13 || view.getUint32(12) !== 0x49484452 ||
      view.getUint32(16) !== 200 || view.getUint32(20) !== 200 ||
      a[24] !== 8 || a[25] !== 2 || a[26] !== 0 || a[27] !== 0 || a[28] > 1) throw protocolError();
  if (!/^[a-f0-9]{64}$/.test(expectedHash) || !globalThis.crypto?.subtle) throw protocolError();
  const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
  const hex = Array.from(digest, b => b.toString(16).padStart(2,"0")).join("");
  if (hex !== expectedHash) throw new ApiError("protocol", "Saved image does not match the recorded SHA-256. Refresh run details.");
  return new Blob([bytes], {type: "image/png"});
}
export function createRoundService(client = createApiClient()) {
  return {
    async getRounds(id: string, signal?: AbortSignal) {
      const rows = await client.json(roundPath(id), 200, decodeRounds, {signal});
      if (rows.some(row => row.run_id !== id)) throw protocolError();
      return rows.map(mapRound);
    },
    async getRound(id: string, number: number, signal?: AbortSignal) {
      if (!isRoundNumber(number)) throw new ApiError("input", "Invalid round number.");
      const row = await client.json(roundPath(id,number), 200, decodeRound, {signal});
      if (row.run_id !== id || row.round_number !== number) throw protocolError();
      return mapRound(row);
    },
    async getImage(round: SavedRound, signal?: AbortSignal) {
      if (!isRunId(round.runId) || !isRoundNumber(round.number) || round.status === "error" ||
          !round.imageSha256 || round.imageUrl !== roundImagePath(round.runId,round.number)) {
        throw new ApiError("input", "No verified saved image is registered for this round.");
      }
      const bytes = await client.png(round.imageUrl, signal);
      const blob = await verifyPng(bytes, round.imageSha256);
      if (signal?.aborted) throw new ApiError("aborted", "Request canceled.");
      return blob;
    },
  };
}
export const roundService = createRoundService();
