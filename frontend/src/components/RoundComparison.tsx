import { useState } from "react";
import type { CSSProperties } from "react";
import type { PaintingRound, RunSummary } from "../types/studio";

interface ComparisonProps {
  rounds: PaintingRound[];
  selectedRound: number;
  onSelectRound: (round: number) => void;
}

interface RoundComparisonProps extends ComparisonProps {
  run: RunSummary;
  onReturn: () => void;
}

const roundLabel = (round: PaintingRound) => `Round ${String(round.number).padStart(2, "0")}`;

function ComparisonCard({
  round,
  selected,
  onSelect,
}: {
  round: PaintingRound;
  selected: boolean;
  onSelect: () => void;
}) {
  const feedback = round.feedback;
  const decision = feedback?.decision ?? "PENDING";

  return (
    <article className={`comparison-card ${selected ? "selected" : ""}`}>
      <button
        className="comparison-round-label"
        type="button"
        onClick={onSelect}
        aria-pressed={selected}
      >
        <span>{roundLabel(round)}</span>
        <small>{feedback ? `${feedback.score}/10` : "Pending"}</small>
      </button>
      <div
        className="comparison-preview"
        role="img"
        aria-label={`${roundLabel(round)} original image preview placeholder`}
      >
        <h3>{roundLabel(round)} PNG</h3>
        <p>{round.imageAvailable ? "Original file preview slot" : "Original image unavailable"}</p>
        <code>Expected size: 200 × 200 RGB</code>
      </div>
      <strong className={`comparison-decision ${decision.toLowerCase()}`}>{decision}</strong>
      <p className="comparison-summary">
        {round.comparisonSummary ?? "Critic review is not available for this round."}
      </p>
    </article>
  );
}

export function RoundComparison({
  run,
  rounds,
  selectedRound,
  onReturn,
  onSelectRound,
}: RoundComparisonProps) {
  const [left, setLeft] = useState(rounds[0].number);
  const [right, setRight] = useState(rounds[1].number);
  return (
    <section className="round-comparison" aria-labelledby="comparison-heading">
      <div className="page-heading">
        <h2 id="comparison-heading">Compare saved rounds</h2>
        <p>Same historical run · equal-scale original snapshots · no new inference.</p>
      </div>
      <div className="divider" />
      <div className="comparison-pair">
        {([left, right] as const).map((number, index) => {
          const round = rounds.find(r => r.number === number)!;
          return <div key={index} className="comparison-card">
            <label>{index === 0 ? "First round" : "Second round"}
              <select value={number} onChange={event => (index === 0 ? setLeft : setRight)(Number(event.target.value))}>
                {rounds.map(r => <option key={r.number} value={r.number} disabled={r.number === (index === 0 ? right : left)}>{roundLabel(r)}</option>)}
              </select>
            </label>
            <ComparisonCard round={round} selected={selectedRound === round.number} onSelect={() => onSelectRound(round.number)}/>
          </div>;
        })}
      </div>
      <div className="comparison-actions">
        <button className="secondary-button" type="button" onClick={onReturn}>
          Return to single canvas
        </button>
        <button className="primary-button" type="button" disabled title="Demonstration only in mock preview">
          Export evidence ZIP
        </button>
      </div>
      <p className="comparison-note">Mock preview slots only; no image files or evidence archives.</p>
    </section>
  );
}

export function ScoreInspector({ rounds, selectedRound, onSelectRound }: ComparisonProps) {
  const reviewedRounds = rounds.filter((round) => round.feedback !== null);

  return (
    <aside className="score-inspector" aria-labelledby="score-heading">
      <div className="score-heading">
        <h2 id="score-heading">Critic score progression</h2>
        <p>Subjective · actual round numbers</p>
      </div>
      <div className="score-chart" aria-label="Critic scores from zero to ten">
        {rounds.map((round) => {
          const score = round.feedback?.score ?? null;
          const chartStyle =
            score === null ? undefined : ({ "--score-height": `${score * 15}px` } as CSSProperties);

          return (
            <button
              className={`score-bar-button ${selectedRound === round.number ? "selected" : ""}`}
              type="button"
              onClick={() => onSelectRound(round.number)}
              disabled={score === null}
              aria-label={
                score === null
                  ? `${roundLabel(round)}, score unavailable`
                  : `Select ${roundLabel(round)}, score ${score} out of 10`
              }
              key={round.number}
            >
              <strong>{score ?? "—"}</strong>
              <span className={`score-bar ${score === null ? "missing" : ""}`} style={chartStyle} />
              <small>R{String(round.number).padStart(2, "0")}</small>
            </button>
          );
        })}
      </div>
      <p className="score-scale">0–10 scale · missing scores omitted</p>
      <div className="divider" />
      <div className="score-table">
        {reviewedRounds.map((round) => (
          <button type="button" onClick={() => onSelectRound(round.number)} key={round.number}>
            <span>{roundLabel(round)}</span>
            <strong className={round.feedback?.decision.toLowerCase()}>
              {round.feedback?.score} · {round.feedback?.decision}
            </strong>
          </button>
        ))}
      </div>
      <div className="comparison-warning">
        <strong>Warning</strong>
        <span>Unavailable images cannot be compared</span>
      </div>
      <p className="score-disclaimer">
        Score trend is not an objective quality measure. Select a reviewed round to inspect its
        image.
      </p>
    </aside>
  );
}
