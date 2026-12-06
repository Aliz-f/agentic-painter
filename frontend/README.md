# Agentic Painter frontend — mock-only import

Adapted from the owner-provided Figma Make export `Agentic Painter Studio.zip` (SHA-256 e24d4d0960c5f7faf1a6b30caa457b7a24dc7f0cdfa556c232fb308787afcf4f). Source of truth: approved [Figma design](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f) and `docs/FRONTEND.md` in the parent repository. Generated UI components and original CSS retained; Figma-specific runtime tooling and external fonts removed. No external font or favicon files redistributed. React/React DOM, Vite, TypeScript and their dependencies require license/security review after install.

```mermaid
flowchart LR
  UI[React UI] --> M[In-memory mock adapter]
  M --> F[Local labeled fixtures]
  M -. Later phase .-> A[Existing local FastAPI]
```

## Run locally

Node.js >=22.12; npm. From this directory:

```sh
npm install --package-lock-only --ignore-scripts
npm ci --ignore-scripts
npm run typecheck
npm run test:mock
npm run build
npm run dev
```

Open http://127.0.0.1:5173. Mock run creation only changes local in-memory state; reload resets the demo. No real API, SSE, image files, downloads, provider calls, or storage. The robot fixture is illustrative; other history entries intentionally lack details. `/states` is an explicit mock gallery. Runtime integration, complete browser/accessibility verification and frontend CI are later gates. The npm lock must be generated and checked against the actual registry; do not hand-create it.
