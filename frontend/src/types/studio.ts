export type RunStatus = "queued" | "running" | "completed" | "failed" | "interrupted";
export type RoundStatus = "pending" | "snapshot_saved" | "reviewed" | "error";
export type Agent = "painter" | "critic" | "system";

export interface HealthState {
  server: "connected" | "checking" | "disconnected";
  modelConfigured: boolean;
}

export interface RunSummary {
  id: string;
  subject: string;
  description?: string;
  status: RunStatus;
  roundLabel: string;
}

export interface HistoryRun extends RunSummary {
  createdAt: string;
  stopReason: string | null;
}

export interface HistoryResponse {
  items: HistoryRun[];
  limit: number;
  offset: number;
}

export interface HistoryQuery {
  limit: number;
  offset: number;
}

export interface StartRunRequest {
  subject: string;
}

export interface PaintingRound {
  number: number;
  status: RoundStatus;
  score: number | null;
  imageAvailable: boolean;
  feedback: CriticFeedback | null;
  comparisonSummary: string | null;
}

export type CriticDecision = "STOP" | "CONTINUE";

export interface CriticFeedback {
  score: number;
  decision: CriticDecision;
  strengths: string[];
  issues: string[];
  suggestions: string[];
  rationale: string;
}

export interface ActivityEvent {
  id: string;
  agent: Agent;
  roundNumber: number | null;
  message: string;
  type: string;
}

export type ConversationAuthor = "user" | "painter" | "critic" | "system";
export type ConversationKind = "message" | "tool-call" | "review" | "handoff";

export interface ToolExecution {
  name: string;
  argumentsText: string;
  resultText: string;
}

export interface ConversationEntry {
  id: string;
  sequence: number;
  author: ConversationAuthor;
  kind: ConversationKind;
  content: string;
  tool: ToolExecution | null;
}

export interface RoundMetrics {
  roundNumber: number;
  score: number | null;
  successfulPrimitives: number | null;
}

export interface ExecutionMetrics {
  elapsedSeconds: number | null;
  reviewedRounds: number | null;
  completedRoundEvents: number | null;
  preparedModelRequests: number | null;
  painterRequests: number | null;
  criticRequests: number | null;
  toolCalls: number | null;
  toolResults: number | null;
  toolErrors: number | null;
  successfulPrimitives: number | null;
  aggregateTokens: number | null;
  billingData: string | null;
  rounds: RoundMetrics[];
}

export interface AgentStage {
  agent: Exclude<Agent, "system">;
  detail: string;
}

export interface WorkspaceFixture {
  health: HealthState;
  run: RunSummary;
  recentRuns: RunSummary[];
  rounds: PaintingRound[];
  selectedRound: number;
  painterStage: AgentStage;
  criticStage: AgentStage;
  events: ActivityEvent[];
  conversation: ConversationEntry[];
  metrics: ExecutionMetrics;
}
