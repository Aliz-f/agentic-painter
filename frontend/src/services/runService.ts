import type { HistoryQuery, StartRunRequest } from "../types/studio.ts";
import { ApiError, createApiClient, protocolError } from "./apiClient.ts";
import { decodeDetail, decodeHealth, decodeHistory, decodeStart, isRunId, mapDetail, mapHealth, mapHistory } from "./apiMappers.ts";

import {validSubject} from "./subject.ts";
export {validSubject} from "./subject.ts";

export function createRunService(client = createApiClient()) {
  return {
    getHealth: async (signal?: AbortSignal) =>
      mapHealth(await client.json("/api/health", 200, decodeHealth, { signal })),
    getRuns: async ({ limit, offset }: HistoryQuery = { limit: 50, offset: 0 }, signal?: AbortSignal) => {
      if (!Number.isSafeInteger(limit) || limit < 1 || limit > 100 || !Number.isSafeInteger(offset) || offset < 0) {
        throw new ApiError("input", "Invalid history page.");
      }
      const page = await client.json(`/api/v1/runs?limit=${limit}&offset=${offset}`, 200, decodeHistory, { signal });
      if (page.limit !== limit || page.offset !== offset) throw protocolError();
      return mapHistory(page);
    },
    getRun: async (id: string, signal?: AbortSignal) => {
      if (!isRunId(id)) throw new ApiError("input", "Invalid run identifier.");
      const row = await client.json(`/api/v1/runs/${id}`, 200, decodeDetail, { signal });
      if (row.id !== id) throw protocolError();
      return mapDetail(row);
    },
    cancelRun: async (id:string) => {
      if(!isRunId(id))throw new ApiError("input","Invalid run identifier.");
      return client.json(`/api/v1/runs/${id}/cancel`,202,value=>{
        if(typeof value!=="object"||value===null||!("run_id" in value)||value.run_id!==id||
          !("cancellation_requested" in value)||value.cancellation_requested!==true)throw protocolError();
        return {runId:id,cancellationRequested:true as const};
      },{cancel:true});
    },
    startRun: async ({ subject }: StartRunRequest) => {
      if (typeof subject !== "string" || !validSubject(subject)) throw new ApiError("input", "Enter a nonblank painting subject of at most 2000 characters.");
      // Explicitly construct the body; never forward extra caller fields.
      return client.json("/api/v1/runs", 202, decodeStart, { body: { subject } });
    },
  };
}

export const runService = createRunService();
