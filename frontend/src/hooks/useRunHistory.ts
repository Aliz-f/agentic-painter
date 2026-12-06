import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { ApiError } from "../services/apiClient";
import { mergeHistory } from "../services/apiMappers";
import { runService } from "../services/runService";
import type { HistoryRun } from "../types/studio";

const PAGE_SIZE = 50;
interface HistoryState {
  key: string;
  items: HistoryRun[];
  nextOffset: number;
  hasMore: boolean;
  loading: boolean;
  loaded: boolean;
  error: ApiError | null;
}
const initial: HistoryState = { key: "", items: [], nextOffset: 0, hasMore: false, loading: true, loaded: false, error: null };

export function useRunHistory(refreshKey: string) {
  const [state, setState] = useState<HistoryState>(initial);
  const request = useRef<AbortController | null>(null);
  const generation = useRef(0);
  const activeKey = useRef(refreshKey);
  useLayoutEffect(() => { activeKey.current = refreshKey; }, [refreshKey]);
  const load = useCallback(async (offset: number, replace: boolean) => {
    const key = activeKey.current;
    request.current?.abort();
    const controller = new AbortController();
    request.current = controller;
    const seq = ++generation.current;
    setState(old => ({ ...old, key, loaded: old.key === key && old.loaded, loading: true, error: null }));
    try {
      const page = await runService.getRuns({ limit: PAGE_SIZE, offset }, controller.signal);
      if (controller.signal.aborted || seq !== generation.current || key !== activeKey.current) return false;
      setState(old => ({ key, ...mergeHistory(old.items, page, replace), loading: false, loaded: true, error: null }));
      return true;
    } catch (error) {
      if (controller.signal.aborted || seq !== generation.current || key !== activeKey.current) return false;
      setState(old => ({ ...old, loading: false, error: error instanceof ApiError ? error : new ApiError("network", "Unable to read history.") }));
      return false;
    }
  }, []);
  const refresh = useCallback(() => load(0, true), [load]);
  useEffect(() => {
    void refresh();
    return () => { request.current?.abort(); generation.current++; };
  }, [refresh, refreshKey]);
  const loadMore = () => {
    if (state.key === refreshKey && !state.loading && state.hasMore) void load(state.nextOffset, false);
  };
  const current = state.key === refreshKey ? state : { ...state, loaded: false, loading: true, error: null };
  return { ...current, refresh, loadMore };
}
