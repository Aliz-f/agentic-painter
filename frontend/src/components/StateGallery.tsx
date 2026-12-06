import { useState } from "react";
import type { StateFixture } from "../types/states";

interface StateGalleryProps {
  fixtures: readonly StateFixture[];
}

const toneLabel = (tone: StateFixture["tone"]) => tone.charAt(0).toUpperCase() + tone.slice(1);

function StateCard({
  fixture,
  onLocalAction,
}: {
  fixture: StateFixture;
  onLocalAction: (fixture: StateFixture) => void;
}) {
  const actionClass = fixture.actionVariant === "primary" ? "primary-button" : "secondary-button";

  return (
    <article className="state-card">
      <h2>{fixture.title}</h2>
      <div className={`state-notice ${fixture.tone}`}>
        <strong>{toneLabel(fixture.tone)}</strong>
        <span>{fixture.message}</span>
      </div>
      <p>{fixture.description}</p>
      {fixture.actionHref ? (
        <a className={`${actionClass} state-action`} href={fixture.actionHref}>
          {fixture.actionLabel}
        </a>
      ) : (
        <button
          className={`${actionClass} state-action`}
          type="button"
          disabled={fixture.actionVariant === "disabled"}
          onClick={() => onLocalAction(fixture)}
        >
          {fixture.actionLabel}
        </button>
      )}
    </article>
  );
}

export function StateGallery({ fixtures }: StateGalleryProps) {
  const [announcement, setAnnouncement] = useState("");

  const handleLocalAction = (fixture: StateFixture) => {
    setAnnouncement(`${fixture.title}: ${fixture.actionLabel} selected in mock preview.`);
  };

  return (
    <main className="state-gallery">
      <div className="state-gallery-heading">
        <div>
          <h1>Execution states &amp; recovery</h1>
          <p>
            Illustrative design states · all actions are local reads unless explicitly starting a
            new run
          </p>
        </div>
        <a href="/" className="state-preview-label">
          Mock preview — no live inference
        </a>
      </div>
      <section className="state-grid" aria-label="Deterministic execution state fixtures">
        {fixtures.map((fixture) => (
          <StateCard fixture={fixture} onLocalAction={handleLocalAction} key={fixture.id} />
        ))}
      </section>
      <p className="sr-only" aria-live="polite">
        {announcement}
      </p>
    </main>
  );
}
