# RUN

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

For real provider mode, set:

```bash
OPENAI_API_KEY=...
TAVILY_API_KEY=...
MOCK_MODE=false
```

For deterministic local mode, no API keys are required:

```bash
MOCK_MODE=true
```

## Run the app

```bash
uvicorn app.main:app --reload --port 8000
```

Open `http://localhost:8000`.

The `/health` endpoint can be used as a readiness probe:

```bash
curl http://localhost:8000/health
# → {"status":"ok","mock_mode":false}
```

## Run tests

```bash
MOCK_MODE=true pytest -v
```

A `conftest.py` at the project root sets `sys.path` so tests work without
`PYTHONPATH` or an editable install. Expected output: **48 tests pass**.

## Run deterministic eval

```bash
MOCK_MODE=true python -m app.eval
```

Expected summary:

```json
{
  "passed": 5,
  "failed": 0
}
```

## Test suite breakdown

| File | Tests | What it covers |
|---|---|---|
| `tests/test_smoke.py` | 5 | Graph compilation and routing basics |
| `tests/test_foundation.py` | 5 | Bug regression: routing boundary, budget, sanitization, grounding |
| `tests/test_comprehensive.py` | 38 | Routing edge cases, budget guard, token estimator, sanitization, grounding audit, mock E2E flows, config, graph compile |

## Useful configuration

| Variable | Purpose |
|---|---|
| `MOCK_MODE` | Runs deterministic fake search/agent behavior without real API keys. |
| `MAX_SEARCH_RESULTS` | Caps Tavily results. |
| `SEARCH_TIMEOUT_SECONDS` | Bounds each search attempt. |
| `SEARCH_MAX_RETRIES` | Controls retry count for failed search. |
| `MAX_CONTEXT_MESSAGES` | Bounds synthesis conversation history. |
| `MAX_RAW_RESEARCH_CHARS` | Caps retrieved text included in prompts. |
| `MAX_INPUT_TOKENS` | Rejects oversized model inputs. |
| `MAX_TOTAL_TOKENS` | Rejects projected per-query total usage. |
| `CHECKPOINT_DB_PATH` | File path for the SQLite database checkpointer (default: `checkpoints.sqlite`). Set to empty/null to use in-memory `MemorySaver`. |

## Known limitations

- Token budget is approximate, not exact billing.
- The frontier claim audit is lexical and transparent, not a full entailment model.
- Search timeout is wrapper-side; production should prefer an HTTP client/provider with native cancellation.

