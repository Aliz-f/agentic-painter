import {shortTitle} from "../services/presentation";
import type { useRunHistory } from "../hooks/useRunHistory";
import type { HistoryRun } from "../types/studio";

export function RestHistory({ history, onOpenRun }: { history: ReturnType<typeof useRunHistory>; onOpenRun: (id: string) => void }) {
  const { items, loading, loaded, error, hasMore, refresh, loadMore } = history;
  return <section className="run-history-screen" aria-labelledby="run-history-heading">
    <div className="page-heading"><h2 id="run-history-heading">Run history</h2><p>Saved executions · newest first</p></div>
    {error && <p role="alert" className="validation-message">{error.message}{items.length ? " Displaying last known history." : ""}</p>}
    {loading && <p role="status">Loading history…</p>}
    {loaded && !loading && !error && !items.length && <p>No saved painting runs yet.</p>}
    <div className="history-table" role="table" aria-label="Saved painting runs">
      <div className="history-table-heading" role="row">
        <span role="columnheader">SUBJECT / RUN</span><span role="columnheader">STATUS</span>
        <span role="columnheader">STOP REASON</span><span role="columnheader">ACTION</span>
      </div>
      <div className="history-records" role="rowgroup">
        {items.map((run: HistoryRun) => <div className="history-record" role="row" key={run.id}>
          <div className="history-subject-cell" role="cell"><span className="short-run-title" title={run.subject}>{shortTitle(run.subject, 76)}</span><small><time dateTime={run.createdAt}>{new Date(run.createdAt).toLocaleString()}</time></small></div>
          <div className="history-status-cell" role="cell"><span className="mobile-cell-label">STATUS</span><span className={`history-status ${run.status}`}>{run.status}</span></div>
          <div className="history-reason-cell" role="cell"><span className="mobile-cell-label">STOP REASON</span><span>{run.stopReason ?? "Unavailable"}</span></div>
          <div className="history-action-cell" role="cell"><button className="secondary-button" type="button" onClick={() => onOpenRun(run.id)}>Open run</button></div>
        </div>)}
      </div>
    </div>
    <div className="history-pagination">
      <p>Showing {items.length} {items.length === 1 ? "record" : "records"}</p>
      <button className="secondary-button" type="button" onClick={loadMore} disabled={loading || !hasMore}>{loading ? "Loading…" : hasMore ? "Load more" : "All loaded"}</button>
      <button className="secondary-button" type="button" onClick={() => void refresh()} disabled={loading}>Refresh</button>
    </div>
  </section>;
}
