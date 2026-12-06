import type { PaintingRound, RunSummary } from "../types/studio";

interface PaintingWorkspaceProps {
  run: RunSummary;
  rounds: PaintingRound[];
  selectedRound: number;
  followLatest: boolean;
  onSelectRound: (round: number) => void;
  onFollowLatest: () => void;
  onCompareRounds: () => void;
}

const roundDetail = (round: PaintingRound) => {
  if (round.status === "reviewed" && round.feedback) {
    return `${round.feedback.score}/10 · ${round.feedback.decision}`;
  }
  if (round.status === "snapshot_saved") return "Saved";
  if (round.status === "error") return "Error";
  return "Pending";
};

export function PaintingWorkspace({
  run,
  rounds,
  selectedRound,
  followLatest,
  onSelectRound,
  onFollowLatest,
  onCompareRounds,
}: PaintingWorkspaceProps) {
  const selected = rounds.find((round) => round.number === selectedRound) ?? rounds[0];
  const roundName = `Round ${String(selected.number).padStart(2, "0")}`;

  return (
    <section className="painting-workspace" aria-labelledby="run-subject">
      <div className="run-heading">
        <div className="subject-status">
          <h2 id="run-subject">{run.subject}</h2>
          <span className={`run-status ${run.status}`}>{run.status}</span>
        </div>
        <p className="mobile-run-summary">
          Illustrative {run.status} state · {roundName}
        </p>
        <p>{run.description}</p>
        <code>{run.id.slice(0, 8)}… · mock run reference</code>
      </div>
      <div className="divider" />
      <div className="canvas-heading">
        <h2>Saved snapshot · {roundName}</h2>
        <code>200 × 200 RGB</code>
      </div>
      <div className="canvas-viewport">
        <div
          className="canvas-placeholder"
          role="img"
          aria-label={`${roundName} image unavailable in mock preview`}
        >
          <h3>{roundName} PNG</h3>
          <p>
            {selected.imageAvailable
              ? "Mock preview slot — no image file"
              : "Saved image pending or unavailable"}
          </p>
          <code>Expected size: 200 × 200 RGB</code>
        </div>
      </div>
      <div className="timeline-heading">
        <h2>Painting rounds</h2>
        <button
          className="secondary-button"
          type="button"
          onClick={onFollowLatest}
          disabled={followLatest}
        >
          {followLatest ? "Following latest" : "Follow latest"}
        </button>
      </div>
      <div className="round-timeline" aria-label="Saved painting rounds">
        {rounds.map((round) => (
          <button
            type="button"
            className={`round-item ${selectedRound === round.number ? "selected" : ""}`}
            onClick={() => onSelectRound(round.number)}
            key={round.number}
            aria-pressed={selectedRound === round.number}
          >
            <span>Round {String(round.number).padStart(2, "0")}</span>
            <small>{roundDetail(round)}</small>
          </button>
        ))}
      </div>
      <div className="artifact-actions">
        <button className="secondary-button" type="button" disabled title="No image file in mock preview">
          Download PNG
        </button>
        <button
          className="secondary-button"
          type="button"
          disabled={rounds.filter((round) => round.imageAvailable).length < 2}
          onClick={onCompareRounds}
        >
          Compare rounds
        </button>
        <button
          className={run.status === "completed" ? "primary-button" : "secondary-button"}
          type="button"
          disabled
          title="Demonstration only in mock preview"
        >
          Export ZIP
        </button>
      </div>
      <p className="artifact-note">
        {run.status === "completed"
          ? "Mock terminal state · no evidence file"
          : "Mock preview · ZIP downloads disabled"}
      </p>
    </section>
  );
}
