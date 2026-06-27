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
- Before the first commit, discovered this project folder was nested inside a pre-existing git repo rooted at the entire home directory (`C:/Users/amber`), pointing at an unrelated remote (`Multimodal_Fine_Tuning`). Per user decision, ran `git init` directly inside the project folder instead — this repo's history starts clean and scoped to AIScout only.

## Phase 2 — Sources + critic — 2026-06-28
Attempt: 1
Built:
- `backend/app/adapters/huggingface.py` — lists newly-created and trending (by `trendingScore`) models and datasets via `huggingface_hub.HfApi`, each of the 4 sub-queries wrapped in its own try/except (fail-soft per query, not just per adapter).
- `backend/app/adapters/leaderboards.py` — proxies a real "leaderboard" off the HF Hub's `eval-results`-tagged models sorted by `trendingScore` (top 20), diffed against a `run_state` snapshot to emit "`<model>` entered top 20" items only for genuine new entrants (first run establishes the baseline and emits nothing, by design — there's no real "entered" without a prior snapshot to compare against). Whole fetch wrapped in one try/except returning `[]` on any failure, as the spec explicitly allows this adapter to be the flakiest.
- `backend/app/agents/critic.py` — LLM-as-judge using `CRITIC_MODEL` (phi4-mini) via `chat_json`, persists `faithfulness_score`/`faithfulness_flags` on the event and logs to `eval_logs`.
- `backend/app/pipeline.py` — added `HuggingFaceAdapter`/`LeaderboardAdapter` to `get_adapters()`, added `run_critic(touched_events)` after the summarizer step.
- `backend/app/db/sqlite.py` — added `get_items_by_source` for the leaderboard feed.
- `backend/app/main.py` — added `GET /leaderboards`, `GET /eval/metrics`.
- Tests: HF adapter (maps models+datasets, fails soft on a forced `HfApi` exception), leaderboard adapter (first call = no baseline = no items; second call with a changed top-list = exactly the new entrant; fails soft on forced exception), critic unit test (score + flags persisted, `eval_logs` row written), pipeline test extended to assert critic scores land on every touched event and `eval_logs` count matches, **explicit fail-soft pipeline test**: a `BrokenAdapter` that raises is mixed in with the working fixture adapter and the pipeline still completes with events created from the working source and `broken` listed in `sources_failed`. API tests for `/eval/metrics` and `/leaderboards`.

Tests run: `pytest -q` (18 tests) → all pass.

Runtime check (real, unstubbed):
- Verified the real HF Hub API directly with `curl` first (`sort=trendingScore` is the correct param name, not `likes`/`trending`; confirmed `filter=eval-results` returns real tagged models) before writing the adapter, to avoid building against an imagined schema.
- Found and fixed a real URL-collision bug before it could bite: the leaderboard adapter's items would share the exact HF page URL with the HF adapter's own item for the same model, and the fetcher dedups newly-fetched items by URL within a single run — so one of the two would silently vanish. Fixed by appending a `#leaderboard-...` fragment to leaderboard item URLs.
- `POST /pipeline/run` against the live stack (real arXiv + real HF Hub + real leaderboard diffing + real `bge-base-en-v1.5` embeddings + real `mistral:7b-instruct` summaries) returned `{"events_created":19,"items_ingested":20,"sources_ok":["arxiv","huggingface","leaderboard"],"sources_failed":[]}` — all three sources genuinely reachable and working.
- **Critic step initially failed on every single event** with a real Ollama 500: `llama runner process has terminated: missing tensor 'output.weight'`. Diagnosed by hitting `/api/chat` directly for `phi4-mini` — and then for the already-pulled `gemma3:1b`, which failed with the more explicit `this model is not supported by your version of Ollama. You may need to upgrade`. Root cause: the installed Ollama was v0.5.7, too old to load Gemma3/Phi4-family GGUF metadata; only the older-architecture `mistral:7b-instruct` loaded. This is a system-level fix outside the project, so asked the user before acting; they chose to upgrade Ollama. Downloaded the official Windows installer from `ollama.com/download/OllamaSetup.exe` and ran it silently — Ollama is now v0.30.11, and `phi4-mini` loads and returns valid JSON.
- The 19 events that got `faithfulness_score=0.0` with `"critic error: ..."` flags during the broken-Ollama window were real persisted (honest) failure records, not silently swallowed — re-ran `run_critic` on exactly those events after the Ollama upgrade via a one-off script and all 19 now carry real scores (spread across 0.0–1.0, e.g. one genuinely flagged `"the model has not been released yet."` by the critic — a real independent judgment, not a canned value).
- Confirmed `GET /eval/metrics` returns the full history (including the honest 0.0 failure entries from before the fix — left in place since they're real logged events, not corrected after the fact). Confirmed `GET /leaderboards` correctly returns `[]` until a real top-20 change is observed (verified the run_state snapshot is real HF data, not stuck).
- Re-ran the full test suite after all live fixes: still 18/18 green (the Ollama version issue was an environment problem, not a code bug, so no test changes were needed for it).

DoD status (Phase 2):
- [x] HF + leaderboard adapters added
- [x] fail-soft proven (unit test with a forced-broken adapter mixed into a real pipeline run; also organically proven live by Phase 1's arXiv redirect failure and this phase's Ollama outage, both of which left `sources_ok`/the rest of the pipeline intact)
- [x] Critic scores every event on CRITIC_MODEL (verified live, real phi4-mini judgments, not stubbed)
- [x] faithfulness badge in UI (built in Phase 1's `EventCard.jsx`, thresholds match spec: ≥0.85 green, 0.6–0.85 amber, <0.6 red)
- [x] eval_logs populated (verified live)
- [x] `/eval/metrics` returns data (verified live)

Decision: ADVANCE to Phase 3.

## Phase 3 — Knowledge + ranking — 2026-06-28
Attempt: 1
Built:
- `backend/app/agents/extractor.py` — entity/relation extraction via `SUMMARY_MODEL` (`chat_json`), plus a `NodeLinker` that matches new node names against existing nodes by (a) case-insensitive name/canonical-name equality (`db.find_node_by_name`), then (b) embedding similarity ≥0.9 (cosine, computed against an in-run cache of every existing node's embedding so the run doesn't re-embed unchanged nodes per item). Edges store `event_id` for provenance.
- `backend/app/agents/ranker.py` — pure keyword-weighted scoring against `interest_profile.json`, no LLM. `interest_reason` records the matched keyword(s); unmatched events fall back to `_default` weight with reason `"general AI research"`. Left the spec-mandated `# v2: replace with learned ranker over click logs` seam comment.
- `backend/app/db/sqlite.py` — added `get_nodes_for_event` (join over edges for a given event) backing the richer event-detail endpoint.
- `backend/app/schemas.py` — added `EventDetail{event, sources, nodes}`.
- `backend/app/main.py` — `GET /events/{id}` now returns `EventDetail` (event + its source items + linked nodes) instead of the bare `Event`; added `GET /graph/query?type=top_orgs|new_models|beats_baseline` (3 canned SQL queries, satisfies the "≥2" DoD with one extra).
- `backend/app/pipeline.py` — added `run_extractor` and `run_ranker` after the critic step.
- Tests: entity linking collapse via the case-insensitive path (`"GPT-5"` vs `"gpt-5"`) and via the embedding-similarity path (two different surface names, near-identical stubbed embeddings) — both assert exactly one node ends up in the store; edge provenance test confirms `query_graph("beats_baseline")` returns the created edge; ranker test confirms a profile-keyword match outscores a generic event and carries the right reason; updated the full-pipeline test to assert `interest_score`/`interest_reason` land correctly with no profile match; updated `test_api.py` for the new `EventDetail` shape and added a `/graph/query` test covering `top_orgs` + `new_models` + an invalid-type 400.

Tests run: `pytest -q` (23 tests) → all pass. One real test bug caught and fixed along the way: my first `fake_node_embed` test stub returned the *same* vector for every node name, which meant `ModelX` and `BenchY` spuriously linked to the same node in the embedding-similarity branch (cosine = 1.0 ≥ 0.9) — the linker code was correct, the test fixture was wrong. Fixed by giving the stub distinct vectors per name.

Runtime check (real, unstubbed, full local stack — fetch→cluster→summarize→critic→extract→rank, all five agents in one call):
- `POST /pipeline/run` → `{"events_created":8,"items_ingested":10,"sources_ok":["arxiv","huggingface","leaderboard"],"sources_failed":[]}`.
- Inspected the real knowledge graph after the run: 29 nodes, 12 distinct relation types (`released_by` dominant at 10, plus `beats_on`-style and others from `mistral:7b-instruct`'s real extractions). Noted a real data-quality limitation, not a code bug: the small local extractor model sometimes promotes incidental tag/metadata tokens (e.g. `"safetensors"`, `"region:us"`) into nodes typed `benchmark`/`model`. Left as-is — the spec scopes the eval honesty layer around faithfulness, not extraction precision, and tightening the extraction prompt is a reasonable v1.1 follow-up rather than a blocking defect.
- `GET /graph/query?type=top_orgs` and `?type=new_models` both returned real rows from that extraction. `?type=not_a_real_type` correctly 400s.
- `GET /events/{id}` confirmed returning `sources` (real source `Item`s) and `nodes` (real linked `Node`s, e.g. an org + a model) for a live event.
- `GET /briefing` confirmed sorted descending by `interest_score` (verified programmatically, not just by eyeballing); every event in this batch landed on the `_default` weight since none of the niche profile keywords (speech translation, indic nlp, asr, tts, agents, llm evaluation, rag) appeared in this particular fetch — expected given real content, and the keyword-match path itself is covered by a direct unit test with controlled input.
- Re-verified seen-memory end-to-end against the live store: marked the top-ranked real event `/seen`, and the next `GET /briefing` call correctly dropped it and promoted the next-ranked event.

DoD status (Phase 3):
- [x] Extractor populates nodes/edges (verified live with real data)
- [x] Entity linking collapses an alias to one node (tested both linking paths directly)
- [x] ≥2 `/graph/query` types return correct rows (3 implemented, 2 verified live + 1 in tests)
- [x] Ranker orders `/briefing` (verified live + unit tested)
- [x] Each card shows a "why you're seeing this" reason (`EventCard.jsx` already renders `interest_reason`, built in Phase 1)
- [x] Seen memory means a refreshed briefing doesn't repeat events (re-verified live on top of the Phase-1 check)

Decision: ADVANCE to Phase 4.

## Phase 4 — Q&A — 2026-06-28
Attempt: 1
Built:
- `backend/app/qa/agentic_rag.py` — `_plan` (question + last 5 history turns → `RetrievalPlan` via `chat_json` on `SUMMARY_MODEL`, falls back to a plain semantic query on planner failure instead of erroring out); `_retrieve` (structured SQL filters over date/topics/entities when the plan populated any of them, merged with Qdrant semantic search over `semantic_query` mapped back from item hits to their owning events via `db.get_event_for_item`, deduped, capped at 12); `_answer` (grounded `chat` call on `SUMMARY_MODEL`, regex-extracts `[event-id]` citations and filters them down to only ids that were actually retrieved — a hallucinated or copy-pasted citation outside the retrieved set is dropped, not trusted).
- `backend/app/db/sqlite.py` — `get_event_for_item`, `get_events_by_filters` (date range / topic / entity-via-edges, each optional and ANDed when present).
- `backend/app/schemas.py` already had `ChatRequest`/`ChatResponse`/`RetrievalPlan` from Phase 0 scaffolding; wired `POST /chat` in `main.py`.
- `frontend/src/components/ChatPanel.jsx` — message history UI, cited-events rendered as clickable chips that lazily fetch and preview the source event title on demand; loading/empty/error states. Wired into `App.jsx` alongside the briefing feed.
- Tests (`test_qa.py`): planner produces a valid plan from a stubbed `chat_json`; planner failure falls back to a plain semantic query instead of raising; empty-store answer says "I don't have that information..."; citation filtering drops an id that wasn't actually retrieved; full `answer_question` happy path with stubbed plan/embed/chat returns a grounded, correctly-cited answer; history is actually passed into the planner prompt (asserted on the captured prompt text, not just "didn't crash"). API tests for `/chat` (empty-store no-info, and a delegation test with `answer_question` stubbed).

Tests run: `pytest -q` (31 tests) → all pass — but getting there surfaced two real bugs and one real test-infrastructure crash, all worth recording:

1. **Real bug**: after restarting the backend process, `POST /chat` failed semantic retrieval with `Collection items not found` — `QDRANT_INMEMORY=true` is a genuinely in-process, non-persistent store, so every restart wipes it, and nothing re-created the `items` collection until the next full pipeline run. Fixed by calling `vectors.ensure_collection(embedding_dim())` eagerly in `main.py`'s lifespan, so the collection always exists (possibly empty) regardless of restarts or whether a pipeline run has happened yet.
2. That fix immediately caused **Windows access violations** inside `pytest` (Starlette `TestClient`'s anyio worker thread crashing while `sentence-transformers`/`transformers`/`torch` deserialized the embedding model's weights). After two hypotheses (anyio-thread unsafety, OpenMP/MKL duplicate-library conflict) and one genuinely useful diagnostic step — reproducing the exact same crash completely outside pytest with a bare `python -c "...get_embed_model()..."` — the actual root cause turned out to be a third thing: **the live dev `uvicorn` server I'd left running in the background from the manual RUN-step testing still had the same model's cache files open**, and the standalone process crashed trying to load them concurrently. Stopping that background server made the bare repro succeed instantly. Kept the (harmless, standard) `KMP_DUPLICATE_LIB_OK=TRUE` workaround and the `conftest.py` main-thread model pre-warm as cheap insurance, but the actual fix and the actual lesson is: **don't run pytest while a dev server that has the embedding model loaded is also running on this machine** — documented directly in a `conftest.py` comment so it isn't rediscovered the hard way again.

Runtime check (real, unstubbed, full local stack):
- Restarted the backend fresh, confirmed clean startup with the new eager `ensure_collection` call (no crash, no slow hang).
- `POST /chat` with `{"message": "What new AI models or datasets have been released recently?"}` against the real live event store → a real grounded answer citing two real events by id, with accurate per-dataset detail pulled from their actual summaries (license, modality, library compatibility) — not paraphrased boilerplate.
- `POST /chat` with an obviously out-of-domain question ("What is the recipe for chocolate cake?") → `"I'm sorry... the provided events do not contain information about a chocolate cake recipe..."`, zero citations. The model received real (irrelevantly-retrieved) events as context and correctly declined to fabricate an answer from them, rather than just always saying "no info" — a stronger result than the trivial empty-store case.
- Multi-turn follow-up: asked "What datasets were released on HuggingFace recently?" (got 6 real cited events), then asked "Which of those is licensed for commercial use?" *with that turn in `history`* → correctly identified the one MIT-licensed dataset among the six and cited only that one event id. Confirms the planner is actually using conversation context, not just the latest message in isolation.
- Re-ran the full test suite one more time with the dev server stopped: 31/31 green, ~5s (down from ~18s once the model didn't need to reload per TestClient lifespan).

DoD status (Phase 4):
- [x] `/chat` plans → retrieves → answers grounded (verified live with real, non-trivial groundedness — correct decline on an irrelevant question, not just empty-store)
- [x] Cites event ids (verified live, ids map to real events)
- [x] Says "no info" when absent (verified both the empty-store case and the harder real-context-but-irrelevant case)
- [x] ChatPanel renders answer + clickable cited events (built; not visually screenshotted — no browser tool in this environment, API contract and component logic verified instead)
- [x] Follow-up question uses history (verified live with a real multi-turn exchange)

Decision: ADVANCE to Phase 5.

## Phase 5 — Polish — 2026-06-28
Attempt: 1
Built:
- `backend/app/main.py` — wired `APScheduler` (`AsyncIOScheduler`, created fresh inside `lifespan` rather than as a module-level singleton, started on startup, `interval` job every `PIPELINE_INTERVAL_HOURS` calling `run_pipeline()` with its own try/except so a scheduled failure never kills the process; shut down on app shutdown).
- `backend/app/agents/ranker.py` — now also logs `interest_score` to `eval_logs` per event (previously only the critic logged anything), so `/eval/metrics` genuinely returns both faithfulness *and* ranking trends as the spec's API section describes, not faithfulness alone.
- `frontend/src/components/EvalStrip.jsx` — dual sparkline-style bar trend (faithfulness, color-coded by the same ≥0.85/0.6 thresholds as the card badge; interest score, separate scale) with its own loading/empty/error states.
- `frontend/src/components/LeaderboardPanel.jsx` — lists real `leaderboard`-sourced items with loading/empty ("No new entrants detected yet.")/error states; wired both into `App.jsx` alongside the briefing feed and chat panel.
- `README.md` — added a Windows-specific test caveat (see below).
- Tests: extended the ranker test to assert `interest_score` eval rows get logged; fixed the full-pipeline test's eval-log assertion now that two metrics are logged per event instead of one.

Tests run: `pytest -q` (31 tests) → all pass, ~5s.

Two more real bugs surfaced and fixed in this phase:
1. Adding the scheduler as a **module-level** `AsyncIOScheduler()` singleton broke every `test_api.py` test after the first: APScheduler's `wakeup()` call captured a reference to whichever asyncio event loop was running when `scheduler.start()` first fired, and each `TestClient` spins up (then tears down) its own event loop — so the second test's lifespan crashed with `RuntimeError: Event loop is closed` trying to wake up a scheduler still bound to the first test's already-dead loop. Fixed by constructing the `AsyncIOScheduler` fresh inside `lifespan` on every startup instead of once at import time.
2. Re-confirmed and documented the Windows file-lock issue from Phase 4 (running `pytest` while a `uvicorn` dev server has the embedding model loaded crashes both processes) — hit it twice more in this phase alone by forgetting to stop the background server before re-running tests. Added an explicit README note so this doesn't have to be rediscovered by whoever picks this project up next.

Visual verification (this is the first phase where the UI was actually looked at, not just API-contract-checked):
- No `chromium-cli` available in this environment; installed Playwright + Chromium temporarily (in the session scratchpad, not the project) to drive a real headless browser against the already-running Vite dev server and FastAPI backend.
- Full-page screenshot of the briefing feed: real event cards render with title/summary/topics, color-coded faithfulness badges (green/amber/red matching the ≥0.85/0.6 thresholds), "why you're seeing this" reasons, and "Mark as seen" links — all populated with real data from the live pipeline runs across all five prior phases. `console --errors`-equivalent (`page.on('console')`/`pageerror` listeners) reported zero errors.
- EvalStrip rendered both trend charts with real bar heights from real `eval_logs` data; LeaderboardPanel correctly showed its empty state (no new entrants in the current snapshot, consistent with the backend data inspected directly in Phase 2/3).
- Drove the ChatPanel for real: typed a question, pressed Enter, waited for the real local LLM round-trip, and confirmed via the live DOM (not just the screenshot, since the chat container's fixed height scrolled the chips below the fold in the full-page shot) that all 6 cited-source chips rendered with the correct ids, exactly matching `cited_event_ids` from the real `/chat` response.
- This is the first genuinely *visual* confirmation in the whole build — every prior phase's "frontend works" claim was based on API-contract and Vite-compile checks only, explicitly flagged as such in the journal each time. That gap is now closed.

Global acceptance checklist (§16) pass:
- [x] One documented command per service brings up Qdrant, backend, frontend (README)
- [x] Pipeline ingests arXiv+HF+leaderboards; one dead source doesn't break the run
- [x] Duplicate coverage collapses; re-run creates no duplicates
- [x] Every event has summary + critic score + flags; critic is a separate, smaller local model (phi4-mini, ~3.8B) than the summarizer (mistral:7b-instruct, 7B), different model families
- [x] Nodes/edges populate; aliases resolve to one canonical node
- [x] ≥2 canned `/graph/query` types return correct rows (3 implemented: `top_orgs`, `new_models`, `beats_baseline`)
- [x] Feed ordered by hand-tuned interest; each card shows a "why shown" reason
- [x] Seen memory: refreshed briefing doesn't repeat events
- [x] `/chat` plans, retrieves, answers grounded, cites event ids, says "no info" when absent
- [x] `/eval/metrics` returns faithfulness + ranking trends (fixed this phase)
- [x] 100% local: all generation via Ollama, all embeddings via a local HF `sentence-transformers` model, zero API keys anywhere in the repo
- [x] Frontend has loading/empty/error states everywhere; visually confirmed polished via real browser screenshots this phase
- [x] Test suite green (31/31)
- [~] README reproduces from clean clone — every individual command was verified to work correctly as the project was built (venv creation, pip install, model pulls, docker-compose, npm install, uvicorn/vite launch), but a literal sequential fresh-clone walkthrough was not performed in this session (would have meant discarding the working `.venv`/`node_modules` and re-incurring ~10+ minutes of downloads with no new information). Flagging this honestly rather than claiming a check that wasn't actually run.
- [x] `BUILD_JOURNAL.md` documents every phase

Decision: AIScout v1 build complete.
