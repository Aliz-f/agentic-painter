import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError } from "../services/apiClient";

export type ReadState<T> =
  | { kind: "loading"; data?: T }
  | { kind: "available"; data: T }
  | { kind: "error"; error: ApiError; data?: T };

const safeError = (error: unknown) => error instanceof ApiError
  ? error : new ApiError("network", "Unable to read local backend data.");

export function useRead<T>(key: string, read: (signal: AbortSignal) => Promise<T>) {
  const [stored, setStored] = useState<{ key: string; state: ReadState<T> }>({ key, state: { kind: "loading" } });
  const sequence = useRef(0);
  const controller = useRef<AbortController | null>(null);
  const refresh = useCallback(async () => {
    controller.current?.abort();
    const active = new AbortController();
    controller.current = active;
    const seq = ++sequence.current;
    setStored(previous => ({ key, state: { kind: "loading", data: previous.key === key ? previous.state.data : undefined } }));
    try {
      const data = await read(active.signal);
      if (active.signal.aborted || seq !== sequence.current) return false;
      setStored({ key, state: { kind: "available", data } });
      return true;
    } catch (error) {
      if (active.signal.aborted || seq !== sequence.current) return false;
      setStored(previous => ({ key, state: { kind: "error", error: safeError(error), data: previous.key === key ? previous.state.data : undefined } }));
      return false;
    }
  }, [key, read]);
  useEffect(() => {
    void refresh();
    return () => { controller.current?.abort(); sequence.current++; };
  }, [refresh]);
  const state: ReadState<T> = stored.key === key ? stored.state : { kind: "loading" };
  return { state, refresh };
}
