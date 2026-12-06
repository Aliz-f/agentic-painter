import {shortTitle} from "../services/presentation";
import type { RunSummary } from "../types/studio";

interface HistorySidebarProps {
  runs: RunSummary[];
  activeRunId?: string;
  activeView: "new" | "history" | "run";
  loading?: boolean;
  hasMore?: boolean;
  error?: string | null;
  onLoadMore?: () => void;
  onRefresh?: () => void;
}

const statusLabel = (run: RunSummary) => {
  const status = run.status.charAt(0).toUpperCase() + run.status.slice(1);
  return run.roundLabel ? `${status} · ${run.roundLabel}` : status;
};

export function HistorySidebar({ runs, activeRunId, activeView, loading=false, hasMore=false, error=null, onLoadMore, onRefresh }: HistorySidebarProps) {
  return (
    <aside className="history-sidebar" aria-label="Studio navigation and recent runs">
      <nav className="primary-navigation" aria-label="Primary navigation">
        <a
          className={activeView === "new" ? "selected" : ""}
          href="/"
          aria-current={activeView === "new" ? "page" : undefined}
        >
          New painting
        </a>
        <a
          className={activeView === "history" ? "selected" : ""}
          href="/runs"
          aria-current={activeView === "history" ? "page" : undefined}
        >
          Run history
        </a>
      </nav>
      <div className="divider" />
      <div className="section-label">
        <span>RECENT RUNS</span>
        <span className="technical" aria-live="polite">{runs.length} loaded</span>
      </div>
      <div className="history-list sidebar-history-scroll" role="region" aria-label="Saved runs, newest first" tabIndex={0} aria-busy={loading}>
        {!runs.length && !loading && !error && <p className="session-note">No saved runs yet.</p>}
        {runs.map((run) => (
          <a
            className={`history-row ${run.id === activeRunId ? "selected" : ""}`}
            href={`/runs/${run.id}`}
            key={run.id}
            aria-label={`${run.subject} — ${statusLabel(run)}`}
            aria-current={run.id === activeRunId ? "page" : undefined}
          >
            <span className="short-run-title" title={run.subject}>{shortTitle(run.subject, 48)}</span>
            <small>{statusLabel(run)}</small>
          </a>
        ))}
      </div>
      {(loading || error || hasMore) && <div className="sidebar-history-controls">
        {loading && <p className="session-note" role="status">Loading runs…</p>}
        {error && <p className="session-note" role="alert">{error}</p>}
        {hasMore && onLoadMore && <button className="secondary-button" type="button" disabled={loading || !!error} onClick={onLoadMore}>Load older runs</button>}
        {error && onRefresh && <button className="secondary-button" type="button" disabled={loading} onClick={onRefresh}>Refresh runs</button>}
      </div>}
      <div className="divider" />
      <p className="eyebrow">LOCAL SESSION</p>
      <p className="session-note">
        One active run at a time. Your browser can disconnect without stopping the run.
      </p>
    </aside>
  );
}
