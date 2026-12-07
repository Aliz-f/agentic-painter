# Model provider and Python environment

## Configure the model

The default configuration in `.env.example` uses:

```dotenv
MODEL_ID=openai/jwwqblcgkizlhxjjbkcp
API_BASE=https://api.lehmus-ai.oulu.fi/v1
LEHMUS_API_KEY=
```

Set a valid credential in the ignored root `.env` or exported environment. Never commit actual credentials. Connect to the university network or VPN when using the default Lehmus endpoint. Both agents share these settings. A compatible alternate model can be used if it supports text, actual images and tool calling; confirm that provider's availability and capabilities. The `openai/` prefix selects the OpenAI-compatible chat-completions adapter in LiteLLM.

```mermaid
flowchart LR
  E[Root environment] --> S[Settings]
  S --> M[ADK LiteLlm model factory]
  M --> A[Native LlmAgent]
  A --> R[ADK Runner]
  R --> L[Configured provider]
```

`app.config.load_settings` reads values without mutating process environment or initializing a model at import time. Exported variables take precedence. The missing key/model/base raises a safe configuration error. The web service permits read-only history when model configuration is absent. Execution controls are validated separately; see [configuration](DEPLOYMENT.md#execution-settings).

## Install Python dependencies

Use Python 3.11 as tested baseline and uv >=0.10.0,<1.0. From `backend/`:

```bash
uv sync --locked
uv run --locked python -c "import google.adk; print(google.adk.__version__)"
```

Alternatively install `requirements.txt` in a Python virtual environment (see [root instructions](../README.md#run-the-cli)). The direct pins `google-adk==2.14.1` and `litellm==1.109.1` remain exact. The lockfile resolves all runtime/development dependencies. For changes to dependencies, use uv and regenerate the runtime-only requirements export, never hand-edit it. Canonical export uses uv 0.10.0:

```bash
uv export --locked --format requirements-txt --no-dev --no-emit-project --no-hashes --no-header --output-file requirements.txt
```

## Diagnose connectivity and inference

Run from `backend/`:

```bash
uv run --locked python -m app.connectivity
uv run --locked python -m app.probe
uv run --locked python -m app.vision_probe
```

The connectivity diagnostic checks direct DNS/TCP/TLS and authenticated GET /models without requesting a completion. A successful response proves metadata access only. A 404 may indicate an unsupported metadata endpoint; it does not prove inference is unavailable. The text probe expects Paris through native ADK with the production transport retry policy, and the vision probe checks randomized colors in an actual PNG. The latter two make real inference requests. Text success alone cannot establish vision or tool capability.

If the model stalls, inspect the safe attempt/error categories, verify the specific configured model is available, check VPN routing and avoid parallel painting runs. Authentication failures need a valid credential/access; a different compatible model may behave differently. Do not disable TLS, publish raw provider logs or increase all deadlines blindly. See [deployment troubleshooting](DEPLOYMENT.md) and [vision](VISION.md).

No CI job uses a real provider credential or external completion.
