import type { HealthState } from "../types/studio";

interface AppHeaderProps {
  health: HealthState;
}

export function AppHeader({ health }: AppHeaderProps) {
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
      <div className="health-indicators" aria-label="Preview environment status">
        <span className="status-success">
          <span className="desktop-health-label">
            {health.server === "connected"
              ? "Backend example: reachable"
              : "Backend example: disconnected"}
          </span>
          <span className="mobile-health-label">
            {health.server === "connected" ? "Backend example: reachable" : "Backend example: disconnected"}
          </span>
        </span>
        <span className="model-health-label">
          {health.modelConfigured ? "Model example: configured" : "Model example: missing"}
        </span>
        <a className="preview-link" href="/states">
          <span className="desktop-health-label">Mock preview — no live inference</span>
          <span className="mobile-health-label">Mock preview — no live inference</span>
        </a>
      </div>
    </header>
  );
}
