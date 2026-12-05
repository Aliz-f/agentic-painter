# Agentic Painter

A multimodal multi-agent AI painting studio built with Google ADK, featuring autonomous Painter–Critic collaboration, iterative visual refinement, real-time monitoring, and local Docker deployment.

**Status:** Phase 00 planning draft; runtime implementation and real model results are not available yet.

```mermaid
flowchart LR
  U[CLI or local web] --> A[Shared application service]
  A --> P[ADK Painter]
  P --> X[200x200 PNG]
  X --> C[ADK Critic]
  C -->|Feedback| P
  C -->|Stop or cap| O[Images and logs]
```

## Design baseline
Python, Google ADK 2.14.1, LiteLLM 1.109.1, Gemma 4 through Lehmus AI, Pillow, FastAPI, SQLite, React/TypeScript/Vite, Figma design and local Docker Compose. No Nginx or production infrastructure.

Default subject: stylized northern lights over a snowy Finnish landscape with a moon, mountains, pine trees and a partially frozen lake.

## Documentation
- [Specification](docs/SPEC.md)
- [Requirements](docs/REQUIREMENTS.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Agent design](docs/AGENTS.md)
- [API](docs/API.md)
- [Data model](docs/DATA_MODEL.md)
- [Testing](docs/TESTING.md)
- [Roadmap](docs/ROADMAP.md)
- [Development workflow](docs/DEVELOPMENT.md)

Planning checks: run python3 scripts/check_docs.py. Runtime installation and execution instructions, real images, conversation and observations will be added after implementation and validation. Lehmus access requires university network/VPN. Keep the key in local environment only.
