import { useRef, useState } from "react";

import type { FormEvent } from "react";
import { validSubject } from "../services/subject";

const MAX_SUBJECT_LENGTH = 2000;

const SUGGESTED_SUBJECT =
  "Create a stylized winter landscape featuring green northern lights across a dark blue night sky, a moon, snow-covered mountains, pine trees and a partially frozen lake reflecting the aurora. Use harmonious colors, layered geometric shapes and a balanced composition.";

interface NewPaintingStudioProps {
  activeRun: boolean;
  blocked?: boolean;
  mock?: boolean;
  draft?: string;
  onDraftChange?: (subject: string) => void;
  onStartRun: (subject: string) => Promise<void>;
}

export function NewPaintingStudio({ onStartRun, activeRun, blocked = false, mock = true, draft, onDraftChange }: NewPaintingStudioProps) {
  const [localSubject, setLocalSubject] = useState("");
  const subject = draft ?? localSubject;
  const setSubject = onDraftChange ?? setLocalSubject;
  const [touched, setTouched] = useState(false);
  const [pending, setPending] = useState(false);
  const submitting = useRef(false);
  const [error, setError] = useState("");
  const trimmedSubject = subject.trim();
  const hasError = touched && !validSubject(subject);
  const canSubmit = validSubject(subject) && !pending && !activeRun && !blocked;

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setTouched(true);
    if (!canSubmit || submitting.current) return;
    submitting.current = true;
    setError("");

    setPending(true);
    try { await onStartRun(trimmedSubject); }
    catch (err) { setError(err instanceof Error ? err.message : "Unable to start run."); }
    finally { submitting.current = false; setPending(false); }
  };

  const useSuggestedSubject = () => {
    setSubject(SUGGESTED_SUBJECT);
    setTouched(false);
  };

  return (
    <section className="new-painting-studio" aria-labelledby="new-painting-heading">
      <div className="page-heading">
        <h2 id="new-painting-heading">Start a painting</h2>
        <p>Describe a subject and let Painter and Critic work together.</p>
      </div>
      <div className="divider" />
      <form className="subject-form" onSubmit={handleSubmit} noValidate>
        <label htmlFor="painting-subject">Painting subject</label>
        <div className={`subject-field ${hasError ? "invalid" : ""}`}>
          <textarea
            id="painting-subject"
            value={subject}
            disabled={pending}
            onChange={(event) => setSubject(event.target.value)}
            onBlur={() => setTouched(true)}
            placeholder="Describe what you would like the agents to paint…"
            aria-invalid={hasError}
            aria-describedby={`subject-count${hasError ? " subject-error" : ""}`}
          />
          <span id="subject-count">
            {Array.from(subject).length} / {MAX_SUBJECT_LENGTH}
          </span>
        </div>
        {hasError && (
          <p className="validation-message" id="subject-error" role="alert">
            Enter a nonblank subject of at most 2000 characters.
          </p>
        )}
        <div className="form-actions">
          <button className="primary-button" type="submit" disabled={!canSubmit}>
            {pending ? (mock ? "Preparing mock run…" : "Starting run…") : "Generate painting"}
          </button>
          <button
            className="secondary-button"
            type="button"
            onClick={useSuggestedSubject}
            disabled={pending}
          >
            Use suggested subject
          </button>
        </div>
      </form>
      {error && <p role="alert" className="validation-message">{error}</p>}
      {activeRun && <p role="status">{mock ? "A mock run is active. Reload to reset this preview." : "A run is active. Refresh saved status before starting another."}</p>}
      <p className="run-limit-note">One active run · fixed 30-round limit</p>
      <div className="empty-canvas" role="img" aria-label="Empty painting canvas">
        <h3>Your canvas starts here</h3>
        <p>Saved snapshots appear after the Painter completes a turn.</p>
      </div>
      <p className="request-note">{mock ? "Mock preview: submitting creates local demo state only; no model requests." : "Generate sends one real start request to the local backend. The backend owns the run."}</p>
    </section>
  );
}
