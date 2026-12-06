import {shortTitle} from "../services/presentation";
import { useEffect, useState } from "react";
import type { HistoryQuery, HistoryResponse } from "../types/studio";
import type { HistoryRun } from "../types/studio";

const PAGE_SIZE = 4;

interface RunHistoryProps {
  getRuns: (query: HistoryQuery) => Promise<HistoryResponse>;
  onOpenRun: (run: HistoryRun) => void;
}

const formatCreatedAt = (createdAt: string) =>
  new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "2-digit",
    timeZone: "UTC",
  }).format(new Date(createdAt));

const statusLabel = (status: HistoryRun["status"]) =>
  status.charAt(0).toUpperCase() + status.slice(1);

export function RunHistory({ onOpenRun, getRuns }: RunHistoryProps) {
  const [runs, setRuns] = useState<HistoryRun[]>([]);
  const [hasMore, setHasMore] = useState(true);
  const [loading, setLoading] = useState(true);
  const [announcement, setAnnouncement] = useState("");

  const loadPage = async (offset: number, replace: boolean) => {
    setLoading(true);
    const response = await getRuns({ limit: PAGE_SIZE, offset });
    setRuns((current) => replace ? response.items : [...current, ...response.items.filter(item => !current.some(run => run.id === item.id))]);
    setHasMore(response.items.length === PAGE_SIZE);
    setLoading(false);
    return response.items.length;
  };

  useEffect(() => {
    void loadPage(0, true);
  }, []);

  const loadMore = async () => {
    if (loading || !hasMore) return;
    await loadPage(runs.length, false);
  };

  const refresh = async () => {
    if (loading) return;
    const count = await loadPage(0, true);
    setAnnouncement(`History refreshed. Showing ${count} records.`);
  };

  return (
    <section className="run-history-screen" aria-labelledby="run-history-heading">
      <div className="page-heading">
        <h2 id="run-history-heading">Run history</h2>
        <p>Saved executions · newest first</p>
      </div>

      <div className="history-table" role="table" aria-label="Saved painting runs">
        <div className="history-table-heading" role="row">
          <span role="columnheader">SUBJECT / RUN</span>
          <span role="columnheader">STATUS</span>
          <span role="columnheader">STOP REASON</span>
          <span role="columnheader">ACTION</span>
        </div>
        <div className="history-records" role="rowgroup">
          {runs.map((run) => (
            <div className="history-record" role="row" key={run.id}>
              <div className="history-subject-cell" role="cell">
                <span className="short-run-title" title={run.subject}>{shortTitle(run.subject, 76)}</span>
                <small>
                  {formatCreatedAt(run.createdAt)} · {run.roundLabel}
                </small>
              </div>
              <div className="history-status-cell" role="cell">
                <span className="mobile-cell-label">STATUS</span>
                <span className={`history-status ${run.status}`}>{statusLabel(run.status)}</span>
              </div>
              <div className="history-reason-cell" role="cell">
                <span className="mobile-cell-label">STOP REASON</span>
                <span>{run.stopReason ?? "Unavailable"}</span>
              </div>
              <div className="history-action-cell" role="cell">
                <button className="secondary-button" type="button" onClick={() => onOpenRun(run)}>
                  Open run
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="history-pagination">
        <p>
          Showing {runs.length} {runs.length === 1 ? "sample record" : "sample records"}
        </p>
        <button
          className="secondary-button"
          type="button"
          onClick={loadMore}
          disabled={loading || !hasMore}
        >
          {loading && runs.length > 0 ? "Loading…" : hasMore ? "Load more" : "All loaded"}
        </button>
        <button className="secondary-button" type="button" onClick={refresh} disabled={loading}>
          Refresh
        </button>
      </div>
      <p className="history-disclaimer">Mock history records · reload resets the demo</p>
      <p className="sr-only" aria-live="polite">
        {announcement}
      </p>
    </section>
  );
}
