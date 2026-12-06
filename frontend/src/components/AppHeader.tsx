import type { HealthState } from "../types/studio";

interface AppHeaderProps {
  health: HealthState;
}

export function AppHeader({ health }: AppHeaderProps) {
  const serverLabel = "Backend: " + (health.server === "connected" ? "reachable" : health.server === "checking" ? "checking" : "disconnected");
  const modelLabel = "Model: " + (health.server !== "connected" ? "unknown" : health.modelConfigured ? "configured" : "missing");
  return (
    <header className="app-header">
      <div className="brand">
        <a className="brand-mark" href="/" aria-label="New painting">
          AP
        </a>
        <div className="brand-labels">
          <h1>Agentic Painter</h1>
          <p>AUTONOMOUS PAINTING STUDIO</p>
        </div>
        <nav className="mobile-navigation" aria-label="Mobile navigation">
          <a href="/runs">History</a>
        </nav>
      </div>
      <div className="health-indicators" aria-label="Environment status">
        <span className={health.server === "connected" ? "status-success" : "status-neutral"}>
          <span className="desktop-health-label">{serverLabel}</span>
          <span className="mobile-health-label">{serverLabel}{` · ${modelLabel}`}</span>
        </span>
        <span className="model-health-label">{modelLabel}</span>
        <span className="rest-mode-label">Local REST + SSE</span>
      </div>
    </header>
  );
}
