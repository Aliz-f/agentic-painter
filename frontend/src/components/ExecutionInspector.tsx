import { useState } from "react";
import type {
  ActivityEvent,
  AgentStage,
  ConversationEntry,
  ExecutionMetrics,
  PaintingRound,
} from "../types/studio";

interface ExecutionInspectorProps {
  events: ActivityEvent[];
  painterStage: AgentStage;
  criticStage: AgentStage;
  selectedRound: PaintingRound;
  conversation: ConversationEntry[];
  metrics: ExecutionMetrics;
}

type InspectorTab = "activity" | "feedback" | "logs" | "metrics";

function StageCard({ stage }: { stage: AgentStage }) {
  return (
    <div className={`stage-card ${stage.agent}`}>
      <h3>{stage.agent === "painter" ? "Painter" : "Critic"}</h3>
      <p>{stage.detail}</p>
    </div>
  );
}

function EventItem({ event }: { event: ActivityEvent }) {
  const source =
    event.agent === "critic" ? "Critic" : event.agent === "painter" ? "Painter" : "System";
  return (
    <article className={`event-item ${event.agent}`}>
      <p className="event-source">
        {source}
        {event.roundNumber ? ` · Round ${String(event.roundNumber).padStart(2, "0")}` : ""}
      </p>
      <p>{event.message}</p>
      <code>{event.type}</code>
    </article>
  );
}

function FeedbackSection({
  label,
  items,
  emptyLabel,
  accent = false,
}: {
  label: string;
  items: string[];
  emptyLabel: string;
  accent?: boolean;
}) {
  return (
    <section className={`feedback-section ${accent ? "accent" : ""}`}>
      <h3>{label}</h3>
      {items.length > 0 ? items.map((item) => <p key={item}>{item}</p>) : <p>{emptyLabel}</p>}
    </section>
  );
}

function FeedbackPanel({ round }: { round: PaintingRound }) {
  const roundLabel = String(round.number).padStart(2, "0");

  if (!round.feedback || round.status !== "reviewed") {
    return (
      <div
        className="feedback-panel"
        role="tabpanel"
        id="feedback-panel"
        aria-labelledby="feedback-tab"
      >
        <p className="eyebrow">SELECTED ROUND · {roundLabel}</p>
        <div className="pending-review">
          <h3>Review pending</h3>
          <p>Critic feedback will appear after the saved image has been evaluated.</p>
        </div>
        <div className="connection-notice">
          <strong>Info</strong>
          <span>Waiting for Critic review</span>
        </div>
        <p className="journal-note">No score or decision is available yet</p>
      </div>
    );
  }

  const { feedback } = round;
  const isStop = feedback.decision === "STOP";

  return (
    <div
      className="feedback-panel"
      role="tabpanel"
      id="feedback-panel"
      aria-labelledby="feedback-tab"
    >
      <p className="eyebrow">SELECTED ROUND · {roundLabel}</p>
      <div className={`score-decision ${isStop ? "stop" : "continue"}`}>
        <strong>{feedback.score} / 10</strong>
        <span>{feedback.decision}</span>
      </div>
      <p className="subjective-note">Subjective Critic evaluation</p>
      <div className="divider" />
      <FeedbackSection
        label="Strengths"
        items={feedback.strengths}
        emptyLabel="None reported."
        accent
      />
      <FeedbackSection label="Issues" items={feedback.issues} emptyLabel="None reported." />
      <FeedbackSection
        label="Suggestions"
        items={feedback.suggestions}
        emptyLabel="None reported."
      />
      <section className="feedback-section">
        <h3>Rationale</h3>
        <p>{feedback.rationale}</p>
      </section>
      <div className={`decision-notice ${isStop ? "success" : "continue"}`}>
        <strong>{isStop ? "Success" : "Continue"}</strong>
        <span>{isStop ? "Critic approved · terminal run" : "Critic requested another round"}</span>
      </div>
      <p className="journal-note">Illustrative review · not evidence</p>
    </div>
  );
}

const conversationLabel = (entry: ConversationEntry) =>
  `${entry.author.toUpperCase()} · ${entry.kind.replace("-", " ")}`;

function ToolDetails({ entry }: { entry: ConversationEntry }) {
  if (!entry.tool) return null;

  return (
    <details className="tool-details" open>
      <summary>ARGUMENTS / RESULT</summary>
      <div className="tool-detail-content">
        <div>
          <span>ARGUMENTS</span>
          <pre>{entry.tool.argumentsText}</pre>
        </div>
        <div>
          <span>RESULT</span>
          <pre>{entry.tool.resultText}</pre>
        </div>
        <p>Illustrative payload, not a raw event</p>
      </div>
    </details>
  );
}

function ConversationPanel({ entries }: { entries: ConversationEntry[] }) {
  return (
    <div className="conversation-panel" role="tabpanel" id="logs-panel" aria-labelledby="logs-tab">
      <div className="conversation-heading">
        <h3>Visible conversation</h3>
        <span>Sequence order</span>
      </div>
      <div className="conversation-list" aria-label="Visible messages and tool history">
        {entries.map((entry) => (
          <article
            className={`conversation-entry ${entry.author}`}
            key={entry.id}
            data-sequence={entry.sequence}
          >
            <p className="conversation-author">{conversationLabel(entry)}</p>
            <p>{entry.content}</p>
            <ToolDetails entry={entry} />
          </article>
        ))}
      </div>
      <p className="journal-note">Visible journal only · no hidden reasoning</p>
    </div>
  );
}

const metricValue = (value: number | string | null, suffix = "") =>
  value === null ? "Unavailable" : `${value}${suffix}`;

function MetricCard({
  label,
  value,
  suffix,
}: {
  label: string;
  value: number | null;
  suffix?: string;
}) {
  return (
    <div className="metric-card">
      <span>{label}</span>
      <strong className={value === null ? "unavailable" : ""}>{metricValue(value, suffix)}</strong>
    </div>
  );
}

function MetricsPanel({ metrics }: { metrics: ExecutionMetrics }) {
  const detailRows = [
    ["Completed-round events", metrics.completedRoundEvents],
    ["Painter requests", metrics.painterRequests],
    ["Critic requests", metrics.criticRequests],
    ["Tool calls", metrics.toolCalls],
    ["Tool results", metrics.toolResults],
    ["Successful primitives", metrics.successfulPrimitives],
    ["Aggregate tokens", metrics.aggregateTokens],
    ["Billing data", metrics.billingData],
  ] as const;

  return (
    <div className="metrics-panel" role="tabpanel" id="metrics-panel" aria-labelledby="metrics-tab">
      <p className="eyebrow">OBSERVED EXECUTION COUNTERS</p>
      <div className="metrics-grid">
        <MetricCard label="Elapsed" value={metrics.elapsedSeconds} suffix=" s" />
        <MetricCard label="Requests" value={metrics.preparedModelRequests} />
        <MetricCard label="Reviewed" value={metrics.reviewedRounds} />
        <MetricCard label="Tool errors" value={metrics.toolErrors} />
      </div>
      <div className="divider" />
      <h3 className="metrics-heading">Per-round summary</h3>
      <div className="round-metrics">
        {metrics.rounds.map((round) => (
          <div className="round-metric" key={round.roundNumber}>
            <span>Round {String(round.roundNumber).padStart(2, "0")}</span>
            <small>
              {metricValue(round.score, "/10")} · {metricValue(round.successfulPrimitives)} primitives
            </small>
          </div>
        ))}
      </div>
      <div className="observed-details">
        {detailRows.map(([label, value]) => (
          <div key={label}>
            <span>{label}</span>
            <strong className={value === null ? "unavailable" : ""}>{metricValue(value)}</strong>
          </div>
        ))}
      </div>
      <p className="metrics-disclaimer">
        Prepared model requests and recorded tools, not billing data. Aggregate tokens unavailable.
      </p>
      <div className="connection-notice">
        <strong>Info</strong>
        <span>Mock fixture counters</span>
      </div>
    </div>
  );
}

export function ExecutionInspector({
  events,
  painterStage,
  criticStage,
  selectedRound,
  conversation,
  metrics,
}: ExecutionInspectorProps) {
  const [activeTab, setActiveTab] = useState<InspectorTab>("activity");

  return (
    <aside className="execution-inspector" aria-labelledby="inspector-heading">
      <h2 id="inspector-heading">Execution inspector</h2>
      <div className="inspector-tabs" role="tablist" aria-label="Inspector views">
        <button
          id="activity-tab"
          type="button"
          role="tab"
          aria-selected={activeTab === "activity"}
          aria-controls="activity-panel"
          onClick={() => setActiveTab("activity")}
        >
          Activity
        </button>
        <button
          id="feedback-tab"
          type="button"
          role="tab"
          aria-selected={activeTab === "feedback"}
          aria-controls="feedback-panel"
          onClick={() => setActiveTab("feedback")}
        >
          Feedback
        </button>
        <button
          id="logs-tab"
          type="button"
          role="tab"
          aria-selected={activeTab === "logs"}
          aria-controls="logs-panel"
          onClick={() => setActiveTab("logs")}
        >
          Logs
        </button>
        <button
          id="metrics-tab"
          type="button"
          role="tab"
          aria-selected={activeTab === "metrics"}
          aria-controls="metrics-panel"
          onClick={() => setActiveTab("metrics")}
        >
          Metrics
        </button>
      </div>
      <div className="divider" />
      {activeTab === "activity" ? (
        <div
          className="activity-panel"
          role="tabpanel"
          id="activity-panel"
          aria-labelledby="activity-tab"
        >
          <p className="eyebrow">LIVE ACTIVITY · illustrative state</p>
          <StageCard stage={painterStage} />
          <StageCard stage={criticStage} />
          <div className="divider" />
          <div className="event-list">
            {events.map((event) => (
              <EventItem event={event} key={event.id} />
            ))}
          </div>
          <div className="connection-notice">
            <strong>Info</strong>
            <span>Simulated activity · no stream</span>
          </div>
          <p className="journal-note">Mock events only; no committed journal</p>
        </div>
      ) : activeTab === "feedback" ? (
        <FeedbackPanel round={selectedRound} />
      ) : activeTab === "logs" ? (
        <ConversationPanel entries={conversation} />
      ) : (
        <MetricsPanel metrics={metrics} />
      )}
    </aside>
  );
}
