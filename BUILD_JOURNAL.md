# AIScout Build Journal

## Phase 1 — Spine — 2026-06-28
Attempt: 1
Built:
- `backend/app/config.py`, `.env.example`, `interest_profile.json` — pydantic-settings config, no API keys, all-local defaults (Ollama mistral:7b-instruct + phi4-mini, sentence-transformers bge-base-en-v1.5).
- `backend/app/db/migrations.sql`, `db/sqlite.py` — SQLite schema (items/events/nodes/edges/eval_logs/run_state) + CRUD helpers, Postgres-portable types.
- `backend/app/db/vectors.py` — Qdrant wrapper (in-memory or Docker), collection sized from the embedding model's actual dim.
- `backend/app/llm/client.py` — single LLM client: `embed` (sentence-transformers), `chat`/`chat_json` (Ollama REST, JSON-mode + fence-stripping + one retry), `check_ollama_ready` fail-fast check.
- `backend/app/adapters/{base.py,arxiv.py}` — arXiv Atom adapter (cs.CL/cs.LG/cs.AI/eess.AS), fails soft per category.
- `backend/app/agents/{fetcher.py,clusterer.py,summarizer.py}` — fetch+dedup+embed+upsert; greedy threshold clustering against last-48h items via Qdrant; multi-doc grounded summarization via `chat_json`.
- `backend/app/pipeline.py`, `app/main.py` — pipeline orchestration; FastAPI app with `/pipeline/run`, `/briefing`, `/events/{id}`, `/events/{id}/seen`; CORS for Vite origin.
- `backend/tests/*` — conftest (in-memory Qdrant + temp SQLite per test), test_adapters/test_clusterer/test_pipeline/test_api.
- `frontend/*` — Vite+React+Tailwind scaffold, `BriefingFeed`/`EventCard` with loading/empty/error states, `api.js` client.
- `docker-compose.yml` (Qdrant), `README.md`.

Tests run: `pytest -q` (backend/tests, 10 tests) -> all pass after two real bugs were found and fixed:
1. Qdrant `Range` filter doesn't accept ISO datetime strings — switched to `DatetimeRange` in `vectors.search`.
2. (Found during RUN step, not in unit tests — see below.)

Runtime check (real, unstubbed, full local stack):
- Started `uvicorn` for real; startup failed once on `check_ollama_ready()` because Ollama reports pulled models with an implicit `:latest` tag (`phi4-mini:latest`) while config asks for `phi4-mini` — fixed by normalizing both sides (strip `:latest`) before comparing.
- `POST /pipeline/run` against the live arXiv API returned 0 items — arXiv's `export.arxiv.org` now redirects `http`→`https` and `httpx.get` doesn't auto-follow that redirect; switched `ARXIV_API` to `https://`.
- Re-ran: `db.set_last_run_at` had stored a naive `datetime.utcnow()` from the failed run, which then crashed `published <= since` (naive vs aware) inside the adapter on the next call — fixed by using `datetime.now(timezone.utc)` everywhere in `fetcher.py`. Deleted the dev `aiscout.db` to clear the bad `run_state` row and re-ran clean.
- Full real run: `{"events_created":33,"items_ingested":33,"sources_ok":["arxiv"],"sources_failed":[]}` — real arXiv fetch, real `bge-base-en-v1.5` embeddings (CPU, since CUDA-enabled torch wasn't pulled in this venv), real `mistral:7b-instruct` summaries via Ollama, all grounded and on-topic (spot-checked several summaries against their source abstracts).
- Re-ran `POST /pipeline/run` a second time: `{"events_created":0,"items_ingested":0,...}` — confirms idempotency (dedup by URL + items-already-clustered check).
- `GET /briefing` returns the 33 events with real titles/summaries/topics.
- Started the Vite dev server; hit an `npm install` issue first (postinstall scripts shell out to `node` via `cmd.exe`, which didn't have Node on `PATH` in the bash session) — fixed by prepending the Node install dir to `PATH` for the install command. Confirmed `GET /` and `GET /src/main.jsx` both serve 200 from Vite, and a CORS preflight-equivalent request from the Vite origin to `/briefing` returns `access-control-allow-origin: http://localhost:5173`. Could not visually screenshot the rendered page (no browser/screenshot tool available in this environment) — confirmed the API contract, CORS, and JS module serving instead.

DoD status (Phase 1):
- [x] config+.env load
- [x] SQLite migrates
- [x] Qdrant connects (in-memory, per user's choice — Docker engine was down)
- [x] Ollama reachable, SUMMARY_MODEL + CRITIC_MODEL pulled, fail-fast verified
- [x] LLM client embed/chat/chat_json work locally (exercised live, not just stubbed)
- [x] arXiv adapter only
- [x] Fetcher→Clusterer→Summarizer run for real
- [x] POST /pipeline/run produces events
- [x] GET /briefing returns them
- [x] Minimal React feed renders them (API/CORS/build verified; visual render not screenshotted — no browser tool)
- [x] Second run = no duplicates (verified live)
- [x] Unit+integration tests green (10/10)

Decision: ADVANCE to Phase 2.

Environment notes for future phases:
- Docker Desktop's Linux engine was not running; `QDRANT_INMEMORY=true` used per user decision. Switch to the real Qdrant container by running `docker compose up -d` and setting `QDRANT_INMEMORY=false` whenever convenient — no code changes needed.
- Backend venv is built from `C:\Users\amber\miniconda3\envs\ml`'s Python 3.11 interpreter (already has CUDA torch cached) via `python -m venv`, not the Windows Store Python stub (not a real install) and not the base miniconda3 (3.13).
- `EMBED_DEVICE` is set to `cuda` in `.env.example`, but `pip install -r requirements.txt` resolved plain `torch==2.12.1+cpu` (CPU-only wheel) into `backend/.venv`, not the CUDA build already cached in the `ml` conda env. `torch.cuda.is_available()` is `False` in this venv, confirmed directly. `llm/client.py`'s `get_embed_model` already falls back to CPU automatically if CUDA init fails, so the live run worked, just slower than GPU. To get real GPU-accelerated embeddings, reinstall torch in `backend/.venv` with the CUDA wheel index (`pip install torch --index-url https://download.pytorch.org/whl/cu121` or similar matching the driver's CUDA 13.1).
- Node.js is installed but not on the default Windows PATH inherited by this Git Bash session; `npm install`/`npm run dev` need `/c/Program Files/nodejs` prepended to `PATH` in this environment.
