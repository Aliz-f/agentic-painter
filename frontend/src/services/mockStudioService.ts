import type {
  HistoryQuery,
  HistoryResponse,
  HistoryRun,
  RunSummary,
  StartRunRequest,
  WorkspaceFixture,
} from "../types/studio.ts";

const workspaceFixture: WorkspaceFixture = {
  health: { server: "connected", modelConfigured: true },
  run: {
    id: "265395db679141f298a04297ba2ddf21",
    subject: "Robot portrait",
    description: "Rounded blue head, yellow eyes, antenna, smile, ear bolts and soft shadow.",
    status: "completed",
    roundLabel: "2 rounds",
  },
  recentRuns: [
    {
      id: "265395db679141f298a04297ba2ddf21",
      subject: "Robot portrait",
      status: "completed",
      roundLabel: "2 rounds",
    },
    {
      id: "8c6ad9d411264d78b14c1f61bf478c5e",
      subject: "Winter landscape",
      status: "completed",
      roundLabel: "30 rounds",
    },
    {
      id: "e4bd088bdd614303823f18374530b84a",
      subject: "Garden scene",
      status: "interrupted",
      roundLabel: "",
    },
  ],
  rounds: [
    {
      number: 1,
      status: "reviewed",
      score: 6,
      imageAvailable: true,
      comparisonSummary: "Smile and antenna need refinement.",
      feedback: {
        score: 6,
        decision: "CONTINUE",
        strengths: ["Recognizable blue robot silhouette and balanced central placement."],
        issues: ["The antenna and facial details need clearer definition."],
        suggestions: ["Refine the eyes, smile and soft grounding shadow."],
        rationale: "The subject is recognizable, but several requested features need another pass.",
      },
    },
    {
      number: 2,
      status: "reviewed",
      score: 10,
      imageAvailable: true,
      comparisonSummary: "Smile and antenna repaired.",
      feedback: {
        score: 10,
        decision: "STOP",
        strengths: [
          "Clear blue head, well-defined antenna and smiling mouth, glowing yellow eyes and soft shadow.",
        ],
        issues: [],
        suggestions: [],
        rationale: "The Critic judged the portrait complete and all requested features visible.",
      },
    },
  ],
  selectedRound: 2,
  painterStage: { agent: "painter", detail: "Round 02 snapshot saved" },
  criticStage: { agent: "critic", detail: "Review complete · STOP" },
  events: [
    {
      id: "104",
      agent: "critic",
      roundNumber: 2,
      message: "Review started",
      type: "critic.started",
    },
    {
      id: "103",
      agent: "painter",
      roundNumber: 2,
      message: "Canvas snapshot saved",
      type: "canvas.updated",
    },
    {
      id: "102",
      agent: "painter",
      roundNumber: 2,
      message: "Drawing batch completed",
      type: "tool.completed",
    },
  ],
  conversation: [
    {
      id: "conversation-1",
      sequence: 1,
      author: "user",
      kind: "message",
      content: "Draw a friendly blue robot portrait.",
      tool: null,
    },
    {
      id: "conversation-2",
      sequence: 2,
      author: "painter",
      kind: "tool-call",
      content: "draw_batch — expand arguments in app",
      tool: {
        name: "draw_batch",
        argumentsText:
          '{\n  "operations": [\n    { "primitive": "ellipse", "count": 1 },\n    { "primitive": "line", "count": 1 }\n  ]\n}',
        resultText: '{\n  "successful_primitives": 2,\n  "errors": []\n}',
      },
    },
    {
      id: "conversation-3",
      sequence: 3,
      author: "critic",
      kind: "review",
      content: "CONTINUE · refine smile and antenna.",
      tool: null,
    },
    {
      id: "conversation-4",
      sequence: 4,
      author: "painter",
      kind: "handoff",
      content: "Refine only the requested details.",
      tool: null,
    },
  ],
  metrics: {
    elapsedSeconds: 89.6,
    reviewedRounds: 2,
    completedRoundEvents: 2,
    preparedModelRequests: 9,
    painterRequests: 5,
    criticRequests: 4,
    toolCalls: 4,
    toolResults: 4,
    toolErrors: 0,
    successfulPrimitives: 20,
    aggregateTokens: null,
    billingData: null,
    rounds: [
      { roundNumber: 1, score: 6, successfulPrimitives: 18 },
      { roundNumber: 2, score: 10, successfulPrimitives: 2 },
    ],
  },
};

const historyRuns: HistoryRun[] = [
  {
    id: "265395db679141f298a04297ba2ddf21",
    subject: "Robot portrait",
    status: "completed",
    roundLabel: "2 rounds",
    createdAt: "2025-12-06T14:32:00Z",
    stopReason: "Critic approved",
  },
  {
    id: "8c6ad9d411264d78b14c1f61bf478c5e",
    subject: "Winter landscape",
    status: "completed",
    roundLabel: "30 rounds",
    createdAt: "2025-12-05T18:10:00Z",
    stopReason: "Round cap",
  },
  {
    id: "e4bd088bdd614303823f18374530b84a",
    subject: "Garden scene",
    status: "interrupted",
    roundLabel: "incomplete",
    createdAt: "2025-12-04T11:45:00Z",
    stopReason: "Process restart",
  },
  {
    id: "ab8f76e22ffc44f6ae3f05ce598cb2c1",
    subject: "Mountain village",
    status: "failed",
    roundLabel: "incomplete",
    createdAt: "2025-12-03T09:20:00Z",
    stopReason: "Execution error",
  },
  {
    id: "7a0d2e1bbf9e4e8fbbcab2971da246f3",
    subject: "Coastal lighthouse",
    status: "completed",
    roundLabel: "12 rounds",
    createdAt: "2025-12-02T16:05:00Z",
    stopReason: "Critic approved",
  },
  {
    id: "d51ebfe57e4240a1a75b7a1c9ec8e2e6",
    subject: "Desert observatory",
    status: "completed",
    roundLabel: "18 rounds",
    createdAt: "2025-12-01T13:18:00Z",
    stopReason: "Critic approved",
  },
  {
    id: "3f9b5483eaff49fb8f584dbe6164b319",
    subject: "Rainy city street",
    status: "failed",
    roundLabel: "incomplete",
    createdAt: "2025-11-30T20:42:00Z",
    stopReason: "Tool error",
  },
];

export interface StudioDataAdapter {
  getWorkspace(id: string): WorkspaceFixture | undefined;
  getRecentRuns(): HistoryRun[];
  getRuns(query: HistoryQuery): Promise<HistoryResponse>;
  getRun(id: string): HistoryRun | undefined;
  hasActiveRun(): boolean;
  startRun(request: StartRunRequest): Promise<RunSummary>;
}

// Only the robot fixture contains illustrative review data. Other history records
// deliberately have no round details; never borrow data across run identities.
const records = [...historyRuns];
const emptyMetrics: WorkspaceFixture["metrics"] = {
  elapsedSeconds: null, reviewedRounds: null, completedRoundEvents: null,
  preparedModelRequests: null, painterRequests: null, criticRequests: null,
  toolCalls: null, toolResults: null, toolErrors: null, successfulPrimitives: null,
  aggregateTokens: null, billingData: null, rounds: [],
};
const newestFirst = () => [...records].sort((a,b) => b.createdAt.localeCompare(a.createdAt));
const hasActiveRun = () => records.some(r => r.status === "queued" || r.status === "running");

export const mockStudioService: StudioDataAdapter = {
  getWorkspace: (id) => {
    const run = records.find(r => r.id === id);
    if (!run) return undefined;
    if (id === workspaceFixture.run.id) {
      return { ...workspaceFixture, run: { ...workspaceFixture.run, ...run }, recentRuns: newestFirst().slice(0, 3) };
    }
    const queued = run.status === "queued";
    return {
      health: workspaceFixture.health, run, recentRuns: newestFirst().slice(0, 3),
      rounds: queued ? [{number: 1, status: "pending", score: null, imageAvailable: false, feedback: null, comparisonSummary: null}] : [],
      selectedRound: queued ? 1 : 0,
      painterStage: { agent: "painter", detail: queued ? "Waiting for first snapshot (mock)" : "No fixture available" },
      criticStage: { agent: "critic", detail: "No review available" },
      events: [], conversation: [], metrics: emptyMetrics,
    };
  },
  getRecentRuns: () => newestFirst().slice(0, 3),
  getRuns: async ({limit, offset}) => ({items: newestFirst().slice(offset, offset + limit), limit, offset}),
  getRun: id => records.find(r => r.id === id),
  hasActiveRun,
  startRun: async ({subject}) => {
    if (!subject.trim() || Array.from(subject).length > 2000) throw new Error("Enter a valid painting subject.");
    if (hasActiveRun()) throw new Error("A mock run is already active. Reload to reset the demo.");
    const run: HistoryRun = {
      id: "f2a94c3e765d4e2b83f07a4d9c1618be", subject: subject.trim(),
      description: "Mock run created locally. No inference request was sent.",
      status: "queued", roundLabel: "awaiting first round", createdAt: new Date().toISOString(), stopReason: null,
    };
    records.push(run);
    return run;
  },
};

export const mockHealth = workspaceFixture.health;
