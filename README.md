# Layer 1 — CloudSpecParser (`ai-l1-native-sdk`)

Part of an 8-layer AI Engineering progression. **Layer 1** builds a model-powered backend application directly on top of the **official `google-genai` SDK**—without agent frameworks—focused on strict JSON contracts, resilience, and observability.

## What This Layer Teaches
- Direct native SDK usage (`google-genai`) with `response_mime_type="application/json"` and Pydantic `response_schema`
- Request timeouts (in milliseconds via `HttpOptions`) and exponential-backoff retries on transient `429`/`5xx` errors
- Token usage & estimated USD cost accounting per request
- FastAPI REST endpoints (`/health`, `/parse`, `/parse/stream`) with Dependency Injection (`Depends`)
- Offline unit & API testing via `dependency_overrides`

## Project Structure
```text
src/cloud_spec_parser/
├── config.py      # Pydantic BaseSettings (.env config)
├── schemas.py     # Strict Pydantic v2 contracts (CloudWorkloadSpec, TokenUsage)
├── llm_client.py  # Native google-genai wrapper + retries + cost tracking
├── parser.py      # Domain prompt + structured extraction & streaming brief
├── api.py         # FastAPI endpoints (/health, /parse, /parse/stream)
└── cli.py         # Command-line runner
tests/
└── test_parser.py # Offline pytest suite (mocked LLM + FastAPI TestClient)
```

## Quick Start

```bash
uv sync
cp .env.example .env
# Add your GEMINI_API_KEY to .env
```

### Run Offline Tests & Linter
```bash
uv run ruff check .
uv run pytest -v
```

### Run CLI (Live Gemini Call)
```bash
uv run python -m cloud_spec_parser.cli \
  "Need 3 Ubuntu 24.04 nodes in Mumbai with 8 vCPU, 32GB RAM and Redis for prod. Budget 45000 INR/month, ISO-27001 required." \
  --stream
```

### Run FastAPI Server
```bash
uv run uvicorn cloud_spec_parser.api:app --reload
# Open http://127.0.0.1:8000/docs
```
