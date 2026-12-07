# Agentic Painter — Submission guide

Source commit: `{{SOURCE_COMMIT}}`

## 1. Introduction

Agentic Painter is an autonomous digital painting application. A user describes a subject, a Painter agent draws it with generic software tools, and a Critic agent evaluates the actual image and proposes improvements. The browser studio shows the saved paintings, individual reviews, agent activity, conversation, scores and execution metrics. The user can compare rounds and download original evidence. The system uses real tool-generated artwork rather than an image-generation API or a predefined subject template.

---

## 2. How to run the project

### 2.1. Recommended: Docker Compose

Install Docker Engine and the Docker Compose v2 plugin on a Linux/POSIX workstation. Extract [the source ZIP](agentic-painter-source.zip) into a new directory and open a terminal there.

```bash
test -f .env || cp .env.example .env
sh scripts/start.sh
```

Open http://127.0.0.1:5173. With a fresh store, History contains eight genuine historical experiments. No API key, VPN or model request is needed to explore them. Existing databases and run files are preserved, not replaced. To start Compose directly, first create the configured data directory (default `mkdir -p data`), then run `docker compose up --build -d --wait`.

### 2.2. Generate a new painting

Edit the ignored root `.env` and set your own authorized Lehmus API key. The current reference configuration is:

```dotenv
MODEL_ID=openai/jwwqblcgkizlhxjjbkcp
API_BASE=https://api.lehmus-ai.oulu.fi/v1
LEHMUS_API_KEY=
```

Connect to the university network or VPN, recreate the services with `sh scripts/start.sh`, and enter a subject in the browser. The default reference model is Gemma 4 31B. Both agents share the configured multimodal tool-capable model. An alternative compatible model may be configured locally, but its results are not reference-model results. Never commit your credential. Health and configuration status do not prove provider connectivity.

To stop services after ending an active run, use `docker compose down`. The host data directory remains intact.

### 2.3. Alternative: standalone CLI

Docker and a browser are not required for the CLI. Configure the root `.env` as above, install Python 3.11 or later and uv, then:

```bash
cd backend
uv sync --locked
uv run --locked python -m app.main --subject "A friendly blue robot portrait"
```

The pinned runtime requirements are also provided for pip installation. See the project README in the source ZIP for native setup, provider diagnostics and optional style/limit arguments. Do not start simultaneous CLI and web runs in the same store.

---

## 3. Our approach

The workflow starts with a white 200 × 200 RGB canvas. The Painter receives the subject and real current image. It chooses and combines generic drawing tools; validated operations update the canvas. One numbered PNG is saved at the end of the Painter turn. The Critic receives exactly those saved image bytes, evaluates them against the subject and returns structured feedback. A CONTINUE decision supplies bounded feedback to the next Painter turn. A validated STOP ends the run successfully; otherwise the native loop ends after 30 completed rounds. Errors, cancellation and time limits are distinct unsuccessful outcomes.

```mermaid
flowchart TD
  U[User subject] --> P[Painter receives current PNG]
  P --> T[Validated drawing tools]
  T --> S[Save original round PNG]
  S --> C[Critic reviews saved PNG]
  C --> D{Decision}
  D -->|CONTINUE before cap| P
  D -->|STOP| E[Completed: Critic approved]
  D -->|CONTINUE at round 30| F[Completed: round cap]
  P --> X[Failure or interruption]
  C --> X
```

---

## 4. Agent architecture and design pattern

The Generator–Critic pattern separates construction from evaluation. It is related to Evaluator–Optimizer: one agent creates a candidate, the other evaluates it, and feedback guides the next candidate. Separation gives each role a specific responsibility and tool boundary rather than mixing painting and judging in one instruction. It does not guarantee independent judgments because both agents use the same configured model.

| Agent | Responsibilities | Boundary |
|---|---|---|
| Painter | Interpret subject and feedback, choose drawing tools, maintain composition and summarize changes | Cannot approve the whole painting or issue a valid Critic STOP |
| Critic | Inspect actual saved PNG, report strengths, issues, suggestions, rationale, optional score and STOP/CONTINUE | Cannot draw or modify the canvas |

Google ADK 2.14.1 provides two distinct `LlmAgent` instances in a native `LoopAgent(max_iterations=30)`. A single Runner invocation yields the framework's events; application code observes them and records evidence, rather than manually scheduling agent turns. The Critic submits a validated review before requesting native `exit_loop` escalation for STOP. A score alone never terminates the run. The current production Critic receives one frozen current-round PNG; previous images were excluded after model confusion in historical experiments.

---

## 5. Drawing tools and multimodal capabilities

Pillow provides deterministic local raster operations on the required 200 × 200 RGB image. Generic tools can update many pixels per call, reducing the cost of constructing a scene pixel by pixel. The Painter chooses their geometry, colors, order and composition.

| Tool category | Examples |
|---|---|
| Basic shapes | fill_background, rectangle, rounded rectangle, ellipse, polygon |
| Lines and curves | line, polyline, Bezier curve, arc |
| Shading and details | gradient, radial gradient, soft brush, points, pattern |
| Atomic batching | draw_batch, up to 20 operations, all committed together or none |

Strict validation rejects invalid operations before committing them. Bounded argument recovery deals with safely recoverable model formatting and coordinate errors. Later rounds have a primitive budget and a significant-pixel-change budget; broad background resets are restricted. These are quantitative safeguards, not proof of semantic preservation. A valid operation may still make artwork worse.

The Painter receives fresh PNG image context; the Critic gets the exact saved round PNG through ADK inline image data and the LiteLLM adapter. Review records bind to that image's SHA-256. The latest drawing-tool improvement normalized the exact explicitly tagged coordinate endpoint 1000 to 999, clarified screen-space arc direction, and reduced the default refinement budget from 35% to 25%. This was an engineering change supported by historical problems and offline regression tests. The eight experiments below predate that change; its artistic benefit has not been established by these images.

---

## 6. System architecture and engineering decisions

```mermaid
flowchart TD
  CLI[Standalone CLI] --> R[Shared run service]
  WEB[React and Vite browser studio] --> API[FastAPI REST and SSE]
  API --> R
  R --> ADK[Native ADK Painter and Critic]
  ADK --> M[LiteLLM and configured model]
  ADK --> P[Pillow canvas]
  ADK --> DB[(SQLite metadata and events)]
  ADK --> F[Original PNGs, reviews and logs]
  DB --> API
  F --> API
```

| Decision | Rationale |
|---|---|
| Modular monolith and lightweight Clean Architecture | Separate presentation, application, domain and infrastructure without creating unnecessary services |
| Native ADK orchestration | Framework controls ordered turns and loop termination |
| SQLite and original files | Local durable metadata, events, and portable byte-exact image evidence |
| REST and Server-Sent Events | Commands and history reads plus live, replayable progress |
| React and Vite | One local browser studio for inspecting real backend state |
| Two-container Docker Compose | Simple reproducible frontend and backend startup, loopback-only browser access |
| Locked Python and npm dependencies | Reproducible installation, testing and CI |

A fresh Docker store imports the checked historical SQLite snapshot and its original files from a read-only mount. Existing stores are skipped; a staging directory and recovery marker protect interrupted initialization. The same API serves the examples and new paintings. No additional database server, public hosting, authentication or mock history is required.

---

## 7. Execution management

A run contains rounds; a completed round has a Painter turn followed by a Critic turn. An agent turn may contain several logical model requests. Each logical request may contain one initial provider attempt and up to three retry attempts. Tool calls are separate from logical model requests.

```mermaid
flowchart TD
  R[Run] --> Q[Round, maximum 30]
  Q --> P[Painter turn]
  Q --> C[Critic turn]
  P --> L[Logical model request]
  C --> L
  L --> A[Provider attempt]
  A --> B[Retry when transient and budget remains]
```

The committed example configuration uses:

| Scope | Limit |
|---|---:|
| Run | 1,800 seconds; 900 logical requests and separately 900 provider attempts |
| Initial Painter turn | 600 seconds; 40 requests; 100 primitives |
| Refinement turn | 540 seconds; 40 requests; 50 primitives; 25% significant pixel change |
| Critic turn | 540 seconds; 10 requests |
| Logical model request | 510 seconds, including retries and backoff |
| Individual provider attempt | 120 seconds |
| Retry policy | 3 additional attempts; exponential backoff 2, 4 and 8 seconds |
| Native loop | 30 completed rounds |

The per-turn fallback call limits if settings are unset are 12, 8 and 5, respectively. Turn limits include an existing separate 60-second hard grace; the earlier applicable deadline clips requests and attempts. A successful response may arrive sooner. A Painter handoff can preserve existing artwork for genuine review when a bounded policy requires it. Normal STOP is Critic-only; the round cap is the other successful terminal condition. Invalid unrecovered reviews, provider errors, cancellation and timeout are not success.

---

## 8. Painting experiments

Eight primary distinct-subject experiments were selected from the historical bundle. All were recorded on 7 December 2026 using `openai/Muse-Glimmer-30B-NVFP4` through the Lehmus endpoint, Python 3.11.18, ADK 2.14.1, LiteLLM 1.109.1 and Pillow 13.0.0. They have the same recorded source fingerprint `1a0502e2c4c6326bc9280730b95964dc30f900740f81f9772fa7b14176def58b` and a 35% refinement limit. They are **not** experiments on the final source commit or the default Gemma reference model. The two later repeat subjects in the earlier ten-run bundle are not part of this selection.

### 8.1. Original subject prompts

| Run | Estimated complexity | Original subject |
|---|---|---|
| [01](results/01-geometric-shapes/summary.json) | Easy | Create a minimalist geometric composition with a large red circle in the center, a small yellow square in the upper-left corner, and a green triangle in the lower-right corner on a dark blue background. Keep the shapes clean and clearly separated. |
| [02](results/02-countryside-house/summary.json) | Easy | Draw a small countryside house with cream-colored walls, a red triangular roof, a brown door, and two blue windows. Place it on green grass beneath a light blue sky with a yellow sun. |
| [03](results/03-sailboat/summary.json) | Medium | Draw a small wooden sailboat floating on calm blue water. Give it a brown hull, a tall mast, and two white triangular sails. Include a clear horizon and a yellow sun in the sky. |
| [04](results/04-blue-robot/summary.json) | Medium | Create a friendly blue robot portrait centered on a pale gray background. Include a rounded rectangular head, glowing yellow eyes, a curved smile, a small antenna, circular ear bolts, metallic highlights, dark blue panel lines, and a soft shadow. |
| [05](results/05-mountain-sunset/summary.json) | Hard | Draw a mountain landscape at sunset with an orange and purple sky, a setting sun, several layers of mountains, a calm lake reflecting the sunlight, dark pine trees in the foreground, and two birds flying above the mountains. |
| [06](results/06-owl/summary.json) | Hard | Draw a cute brown owl sitting on a tree branch at night. Give it large golden eyes, a small orange beak, layered feather patterns, and visible claws gripping the branch. Include a crescent moon and a few stars against a dark blue sky. |
| [07](results/07-cactus/summary.json) | Easy | Draw a green cactus with two upward-curving arms in a terracotta flowerpot. Add small white cactus spines, a simple ground shadow, and a warm beige background. Use a clean minimalist illustration style. |
| [08](results/08-lighthouse/summary.json) | Hard | Illustrate a red-and-white striped lighthouse standing on a rocky coastal cliff. Include a blue ocean, white waves breaking against the rocks, a light beam from the lighthouse, a cloudy evening sky, and a small path leading toward the tower. |

### 8.2. Recorded measurements

| Run | Status and terminal reason | Reviewed rounds | Seconds | Requests | Attempts / retries | Tool invocations / primitives* | Critic scores |
|---|---|---:|---:|---:|---:|---:|---|
| 01 Shapes | Completed: critic_approved | 1 | 61.532 | 4 | 4 / 0 | 2 / 4 | 8 |
| 02 House | Completed: critic_approved | 1 | 89.852 | 3 | 3 / 0 | 1 / 8 | 8 |
| 03 Sailboat | Interrupted: cancelled_by_user | 4 | 1,545.766 | 31 | 33 / 2 | 25 / 89 | 6, 5, 4, 6 |
| 04 Robot | Failed: provider_server_error | 2 | 1,185.809 | 44 | 47 / 3 | 38 / 129 | 4, 6 |
| 05 Mountain | Interrupted: timeout | 5 | 1,800.018 | 51 | 51 / 0 | 43 / 155 | 6, 6, 5, 5, 5 |
| 06 Owl | Interrupted: timeout | 5 | 1,800.013 | 47 | 47 / 0 | 39 / 295 | 5, 5, 6, 5, 5 |
| 07 Cactus | Completed: critic_approved | 1 | 103.870 | 5 | 5 / 0 | 3 / 8 | 8 |
| 08 Lighthouse | Interrupted: timeout | 4 | 1,800.013 | 47 | 47 / 0 | 40 / 224 | 3, 4, 5, 5 |

*Tool invocations and successfully committed primitives are summed across reviewed Painter turns only; unfinished turns may contain additional recorded operations. Request and attempt counts and durations are run-wide checkpoints from original summaries. Scores are subjective Critic outputs, not human ratings.

Three runs completed, four were interrupted and one failed. The bundle contains 23 reviewed rounds. The three successful examples received STOP after their initial painting; the remaining examples show real iterative feedback, but did not complete successfully. No successful multi-round final-source reference-model result is claimed.

---

## 9. Observations on painting quality

The following observations are based on the original numbered PNGs and recorded Critic feedback and Painter metrics, not new inference or a human study. The visual judgments are qualitative. All original images remain unchanged.

### 9.1. Simple compositions

| Geometric shapes | Countryside house | Cactus |
|---|---|---|
| ![Original shapes](results/01-geometric-shapes/round_001.png) | ![Original house](results/02-countryside-house/round_001.png) | ![Original cactus](results/07-cactus/round_001.png) |

The geometric image contains distinct red circle, yellow square and green triangle on dark blue; the triangle is shallow but separated. The house has the requested roof, walls, windows, door, grass, blue sky and sun. The cactus has two curved green arms, white spine dots, terracotta pot and a ground shadow. These three subjects benefited from a small number of well-defined objects, simple colors and few operations. All received STOP/8 in one round, so none demonstrates improvement between rounds.

### 9.2. Sailboat and robot

| Subject | First round | Intermediate or last reviewed round | Last available image |
|---|---|---|---|
| Sailboat | ![Round 1](results/03-sailboat/round_001.png) | ![Round 3](results/03-sailboat/round_003.png) | ![Round 4](results/03-sailboat/round_004.png) |
| Robot | ![Round 1](results/04-blue-robot/round_001.png) | ![Round 2](results/04-blue-robot/round_002.png) | ![Unreviewed partial](results/04-blue-robot/partial.png) |

- **Sailboat:** [Review 1](results/03-sailboat/review_001.json) asks for a distinct second sail and a thin horizon. Round 2 adds white polygon shapes and a line, but merges the sails and hides much of the mast. Rounds 3–4 repeatedly use lines and polygons; white sails and dark vertical masts grow into large, overlapping shapes. Round 4 changes 29.38% of significant pixels and receives 6, equal to the first score, despite a much less coherent boat. The run was cancelled, not approved.
- **Robot:** [Review 1](results/04-blue-robot/review_001.json) identifies the frown, blocky head and missing details. Round 2 uses rounded rectangle, ellipse, arc, line and point tools to make a smaller head, circular side details and soft shadow. The background and antenna remain; the large initial body is replaced by floating panel lines and the mouth is still ambiguous. The Critic raises 4 to 6 but [Review 2](results/04-blue-robot/review_002.json) notes the missing torso and unclear head shape. Round 2 changes 34.95% of significant pixels. A provider HTTP 500 error after bounded retries ends the next turn; the partial image has no corresponding completed review and is not scored as one.

### 9.3. Complex scenes and refinement regressions

| Subject | First round | Intermediate round | Last reviewed round |
|---|---|---|---|
| Mountain sunset | ![Round 1](results/05-mountain-sunset/round_001.png) | ![Round 3](results/05-mountain-sunset/round_003.png) | ![Round 5](results/05-mountain-sunset/round_005.png) |
| Owl | ![Round 1](results/06-owl/round_001.png) | ![Round 3](results/06-owl/round_003.png) | ![Round 5](results/06-owl/round_005.png) |
| Lighthouse | ![Round 1](results/08-lighthouse/round_001.png) | ![Round 3](results/08-lighthouse/round_003.png) | ![Round 4](results/08-lighthouse/round_004.png) |

- **Mountain:** The initial image uses gradients and layered purple polygons, two small white birds and a warm reflection. [Review 1](results/05-mountain-sunset/review_001.json) requests tiered pine edges and a calmer horizontal reflection. Round 2 replaces simple dark foreground triangles with bulky irregular silhouettes; round 3 uses polygons, ellipses, lines and rectangles, producing dark blocks that cover the sky and mountains. Round 3 changes 34.82% of significant pixels; later rounds do not recover the original composition. Scores fall from 6 to 5; the run times out.
- **Owl:** The first image has an identifiable night scene, crescent moon, stars, brown body, golden eyes and branch. [Review 1](results/06-owl/review_001.json) asks for subtle feather layering and visible claws. Later rounds add numerous polylines, polygons and dots; linework crosses the face and obscures the eyes, and the claws remain difficult to distinguish. Round 3's 7.16% significant pixel change still harms a focal detail despite a score rising from 5 to 6. Subsequent rounds introduce dark overlapping wing shapes and end at 5. This demonstrates that a small pixel budget is not sufficient for artistic preservation.
- **Lighthouse:** The first round has a cloudy palette and a cliff-like brown mass but only a small ambiguous tower. [Review 1](results/08-lighthouse/review_001.json) requests a tall striped tower and recognizable waves. Rounds 2–3 use rectangles and other primitives to create a clearly recognizable red-white tower with a beam; this is a genuine partial improvement. The waves and cliff remain ambiguous. [Review 3](results/08-lighthouse/review_003.json) asks for separation of the tower base and clearer rocky edges. Round 4 adds many lines and shapes, obscuring the cliff and waves with crisscrossing strokes while the score remains 5. Round 4 changes 33.98% of significant pixels. The run times out.

### 9.4. Overall evaluation

The easy subjects completed in 61.532–103.870 seconds with three to five logical requests. The five more detailed scenes took 1,185.809–1,800.018 seconds and 31–51 logical requests, without successful completion. Their more complex spatial relationships, requested details and iterative modifications increased both execution cost and opportunities for visual regression. The robot's provider error and the sailboat's user cancellation also show why completion cannot be interpreted as a pure quality metric. This is a small exploratory sample, not a controlled experiment or statistically generalizable benchmark.

The system can create recognizable simple artwork, produce real structured feedback and sometimes improve particular objects (for example, the lighthouse tower). It can also repeatedly draw over previously successful areas. Critic scores sometimes agree with obvious problems, but increases or unchanged scores can accompany degraded images. A pixel cap constrains quantity, not semantic importance. The small flattened canvas, limited model spatial reasoning, ambiguity in tool selection, and absence of comparative acceptance/rollback contribute to these limitations. They are plausible explanations supported by observations, not isolated causal effects.

The source ZIP also contains a separately preserved earlier Gemma robot example with two completed rounds and visible smile/antenna improvements. It is historical and not one of the eight selected Muse experiments. It demonstrates that the mechanism can refine successfully, not that the final source has passed a new live reference-model run.

---

## 10. Submission contents and verification

```text
agentic-painter-submission/
  agentic-painter-source.zip
  results/
    01-geometric-shapes/
    02-countryside-house/
    03-sailboat/
    04-blue-robot/
    05-mountain-sunset/
    06-owl/
    07-cactus/
    08-lighthouse/
  README.md
  SHA256SUMS
```

Each result directory contains available original numbered PNGs, structured review JSON, visible conversation, ordered event records and summary. Interrupted or failed runs can also contain an unreviewed partial image. No absent review, score or image is manufactured. The source archive includes the matching seed snapshot and manifest, locked dependencies, instructions, original historical robot example and automated tests.

Verify the package from its root:

```bash
sha256sum -c SHA256SUMS
```

After extracting source and installing the locked backend environment:

```bash
cd backend
uv run --locked python -c 'from pathlib import Path; from app.infrastructure.persistence.seed import validate_seed_store; print(len(validate_seed_store(Path("../examples/seed-data"))["runs"]))'
uv run --locked python -m app.verify_run ../examples/robot-portrait
```

The seed check verifies inventory, hashes, PNGs, SQLite relationships and evidence projections. The historical robot verifier checks internal original evidence. The strict current-source/reference-model verifier is for a matching, successfully completed new run; these eight recorded Muse experiments do not establish that gate. An interrupted or failed run is not accepted as a completed run by that verifier.

| Assessment area | Where to inspect |
|---|---|
| Distinct agent architecture | Source agent instructions and native ADK workflow; Sections 3–4 |
| Multimodal input | Actual saved PNGs, image-bound reviews, vision adapter; Section 5 |
| Iterative feedback | Raw multi-round PNGs and reviews, Section 9 |
| Valid numbered images | Raw results and seed manifest |
| Generic drawing tools | Tool definitions and original tool traces |
| Native ADK | Pinned dependency and native LlmAgent / LoopAgent / Runner code |
| Reproducibility | Source ZIP, Docker and CLI instructions, tests and checksums |

---

## 11. Limitations and future improvements

The present application retains its fixed canvas, two-agent native workflow and local deployment. It does not automatically roll back an artistically worse round or choose a best image based on an independent human assessment. Future work could test conservative refinement budgets, better targeted feedback, comparative visual evaluation and reversible edits. Such changes require careful validation and are not implemented or claimed here. The documented coordinate, arc and pixel-limit improvements are engineering changes, not verified artistic gains.

Real model access depends on valid credentials, network/VPN, provider availability and model capabilities. Offline tests verify software and internal evidence consistency, not live model compatibility or artistic quality. A final-source, successful reference-model multi-round run and its strict verification remain separate manual acceptance evidence. The historical experiment data is retained honestly even when incomplete.
