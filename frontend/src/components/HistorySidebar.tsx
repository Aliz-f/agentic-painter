import {shortTitle} from "../services/presentation";
import type { RunSummary } from "../types/studio";

interface HistorySidebarProps {
  runs: RunSummary[];
  activeRunId?: string;
  activeView: "new" | "history" | "run";
}

const statusLabel = (run: RunSummary) => {
  const status = run.status.charAt(0).toUpperCase() + run.status.slice(1);
  return run.roundLabel ? `${status} · ${run.roundLabel}` : status;
};

export function HistorySidebar({ runs, activeRunId, activeView }: HistorySidebarProps) {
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
        <span className="technical">{String(runs.length).padStart(2, "0")}</span>
      </div>
      <div className="history-list">
        {runs.map((run) => (
          <a
            className={`history-row ${run.id === activeRunId ? "selected" : ""}`}
            href={`/runs/${run.id}`}
            key={run.id}
            aria-current={run.id === activeRunId ? "page" : undefined}
          >
            <span className="short-run-title" title={run.subject}>{shortTitle(run.subject, 48)}</span>
            <small>{statusLabel(run)}</small>
          </a>
        ))}
      </div>
      <div className="divider" />
      <p className="eyebrow">LOCAL SESSION</p>
      <p className="session-note">
        One active run at a time. Your browser can disconnect without stopping the run.
      </p>
    </aside>
  );
}
