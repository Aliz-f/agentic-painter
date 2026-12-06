import { useCallback, useEffect, useRef, useState } from "react";
import type { MouseEvent } from "react";
import { AppHeader } from "./components/AppHeader";
import { HistorySidebar } from "./components/HistorySidebar";
import { NewPaintingStudio } from "./components/NewPaintingStudio";
import { StudioInspector } from "./components/StudioInspector";
import { RestHistory } from "./components/RestHistory";
import { RestRunDetail } from "./components/RestRunDetail";
import { useRead } from "./hooks/useRead";
import {useLiveRun} from "./hooks/useLiveRun";
import { useRunHistory } from "./hooks/useRunHistory";
import { ApiError } from "./services/apiClient";
import { isActive } from "./services/apiMappers";
import { runService } from "./services/runService";
import { canStartRun, readStartMarker, writeStartMarker } from "./services/startGuard";
import type { HealthState, HistoryRun } from "./types/studio";
import {knownActiveFromHistory,statusChanged} from "./services/integrationState";

const readHealth = (signal: AbortSignal) => runService.getHealth(signal);
function markerStorage(): Storage | undefined {
  try { return window.sessionStorage; } catch { return undefined; }
}

function RunRoute({ id, onStatus }: { id: string; onStatus: (run: HistoryRun) => void }) {
  const live=useLiveRun(id);
  const state=live.snapshot;
  const last=useRef<HistoryRun|null>(null);
  useEffect(()=>{
    if(state.kind==="available"&&statusChanged(last.current,state.data.run)){
      last.current=state.data.run;onStatus(state.data.run);
    }
  },[state,onStatus]);
  return <RestRunDetail id={id} live={live}/>;
}

export default function RestApp() {
  const [path, setPath] = useState(() => window.location.pathname);
  const navigate = useCallback((next: string) => {
    if (next !== window.location.pathname) window.history.pushState({}, "", next);
    setPath(next);
  }, []);
  useEffect(() => {
    const onPop = () => setPath(window.location.pathname);
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);
  const handleLink = (event: MouseEvent<HTMLDivElement>) => {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const link = (event.target as Element).closest("a[href]");
    if (!(link instanceof HTMLAnchorElement) || link.origin !== window.location.origin || link.target || link.hasAttribute("download") || link.search || link.hash) return;
    event.preventDefault(); navigate(link.pathname);
  };

  const health = useRead("health", readHealth);
  const history = useRunHistory(path);
  // Recheck local readiness when returning to the form, rather than relying on
  // the health response from first mounting the application.
  const refreshHealth=health.refresh;
  useEffect(()=>{if(path==="/")void refreshHealth();},[path,refreshHealth]);
  const [starting, setStarting] = useState(false);
  const startingRef = useRef(false);
  const [knownActiveId, setKnownActiveId] = useState<string | null>(null);
  const [uncertain, setUncertain] = useState(() => readStartMarker(markerStorage()));
  const [draft, setDraft] = useState("");
  const [recoveryRead, setRecoveryRead] = useState(false);
  const [notice, setNotice] = useState("");
  const routeId = path.match(/^\/runs\/([a-f0-9]{32})$/)?.[1];
  const isNew = path === "/", isHistory = path === "/runs";

  // History is refreshed by its hook on navigation; no timer or automatic POST.
  useEffect(() => {
    if (!history.loaded || history.loading || history.error) return;
    setKnownActiveId(previous=>knownActiveFromHistory(previous,history.items));
  }, [history.items, history.loaded, history.loading, history.error]);
  const reconcileHistory=history.reconcileRun;
  const onStatus = useCallback((run:HistoryRun) => {
    setKnownActiveId(previous=>isActive(run)?run.id:previous===run.id?null:previous);
    reconcileHistory(run);
  },[reconcileHistory]);

  const status: HealthState = health.state.kind === "available" ? health.state.data :
    { server: health.state.kind === "loading" ? "checking" : "disconnected", modelConfigured: false };
  const hasActive = knownActiveId !== null || history.items.some(isActive);
  const canStart = canStartRun(status, history.loaded && !history.loading && !history.error, hasActive, starting, uncertain);

  const start = async (subject: string) => {
    if (!canStart || startingRef.current) throw new ApiError("conflict", "A new run cannot be started right now.");
    startingRef.current = true;
    setStarting(true);
    setNotice("");
    // Mark before sending: reload/navigation during POST must not hide an unknown outcome.
    writeStartMarker(markerStorage(), true);
    try {
      const result = await runService.startRun({ subject });
      setKnownActiveId(result.run_id);
      writeStartMarker(markerStorage(), false);
      setDraft("");
      navigate(`/runs/${result.run_id}`);
    } catch (error) {
      const failure = error instanceof ApiError ? error : new ApiError("network", "Unable to confirm run creation.", null, true);
      if (failure.uncertainStart) {
        writeStartMarker(markerStorage(), true);
        setUncertain(true);
        setRecoveryRead(false);
        setNotice("The start outcome is unknown. A run may have been allocated. Do not retry until you refresh and inspect history.");
      } else {
        writeStartMarker(markerStorage(), false);
        setNotice(failure.message);
      }
      void health.refresh();
      // A failure only refreshes reads; it never repeats the start request.
      if (failure.uncertainStart) {
        const ok = await history.refresh();
        setRecoveryRead(ok);
      } else void history.refresh();
      throw new Error(failure.uncertainStart ? "Start acknowledgment uncertain. Verify history before trying again." : failure.message);
    } finally {
      startingRef.current = false;
      setStarting(false);
    }
  };

  const refreshReads = async () => {
    const [, ok] = await Promise.all([health.refresh(), history.refresh()]);
    if (uncertain) setRecoveryRead(ok);
  };
  const availability = starting ? "Starting run…" : uncertain ? "Start outcome unknown — inspect history." :
    status.server !== "connected" ? "Check local backend readiness." :
    !status.modelConfigured ? "Model configuration unavailable." :
    hasActive ? "A run is active. Refresh saved status or open the run." :
    !history.loaded || history.loading || history.error ? "History must be available before starting." :
    "Ready to start · no active run known";

  return <div className="app-shell" onClick={handleLink}>
    <AppHeader health={status} mock={false}/>
    <main className={`workspace-layout ${isHistory ? "history-layout" : ""}`}>
      <HistorySidebar runs={history.items.slice(0, 3)} activeRunId={routeId} activeView={isNew ? "new" : isHistory ? "history" : "run"}/>
      {isNew ? <>
        <div className="rest-studio">
          <div className="connection-notice" role="status"><span>{availability}</span>
            <button type="button" className="secondary-button" onClick={() => void refreshReads()} disabled={health.state.kind === "loading" || history.loading || starting}>Refresh status</button>
          </div>
          {health.state.kind === "error" && <p role="alert">{health.state.error.message}</p>}
          {history.error && <p role="alert">{history.error.message}</p>}
          {notice && <p role="alert">{notice}</p>}
          {knownActiveId && <p><a href={`/runs/${knownActiveId}`}>Open known active run</a></p>}
          {uncertain && <div className="connection-notice">
            <p><a href="/runs">Inspect history</a> for a newly allocated run. No automatic retry will occur.</p>
            <button type="button" className="secondary-button" disabled={!recoveryRead || history.loading || !!history.error || hasActive || starting}
              onClick={() => { writeStartMarker(markerStorage(), false); setUncertain(false); setRecoveryRead(false); setNotice("Start outcome reviewed by user. Submit explicitly if appropriate."); }}>
              I checked history; allow a new submission
            </button>
          </div>}
          <NewPaintingStudio activeRun={hasActive} blocked={!canStart} mock={false} draft={draft} onDraftChange={setDraft} onStartRun={start}/>
        </div>
        <StudioInspector activeRun={hasActive} availability={availability}/>
      </> : isHistory ? <RestHistory history={history} onOpenRun={id => navigate(`/runs/${id}`)}/>
      : routeId ? <RunRoute key={routeId} id={routeId} onStatus={onStatus}/>
      : <section className="painting-workspace"><h2>Page not found</h2><a href="/">New painting</a> · <a href="/runs">History</a></section>}
    </main>
  </div>;
}
