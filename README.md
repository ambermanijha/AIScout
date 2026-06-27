# AIScout

A research-intelligence agent for the AI-research firehose (arXiv, HuggingFace Hub, LLM
leaderboards). It clusters duplicate coverage into single events, summarizes each event,
runs a critic agent that scores every summary for faithfulness to its sources, extracts a
lightweight relational knowledge graph, ranks the feed by a hand-tuned interest profile, and
answers free-form questions over its own event store via agentic RAG.

100% local: all generation runs through [Ollama](https://ollama.com), all embeddings run
through a local HuggingFace `sentence-transformers` model. No paid APIs, no API keys.

## Prereqs

Python 3.11+, Node 18+, Docker, and [Ollama](https://ollama.com) installed.

## Run

```bash
# 0. Ollama: pull the two local models (one-time, a few GB each)
ollama pull mistral:7b-instruct   # strong model (summarizer/extractor/QA)
ollama pull phi4-mini             # critic (independent smaller judge)
ollama serve                      # ensure the Ollama server is running on :11434
# (the bge embedding model auto-downloads from HuggingFace on first run)

# 1. Qdrant (optional in dev: QDRANT_INMEMORY=true skips this)
docker compose up -d

# 2. Backend (terminal 1)
cd backend
python -m venv .venv
.venv\Scripts\activate            # Windows  (source .venv/bin/activate elsewhere)
pip install -r requirements.txt
copy .env.example .env            # defaults already point at local Ollama + bge
uvicorn app.main:app --reload --port 8000

# 3. Seed once (first run is slow: downloads the embedding model + runs local inference)
curl -X POST http://localhost:8000/pipeline/run

# 4. Frontend (terminal 2)
cd frontend
npm install
copy .env.example .env            # VITE_API_BASE=http://localhost:8000
npm run dev
```

Services: Ollama `:11434`, Qdrant `:6333`, API `:8000` (`/docs`), UI `:5173`.

Expect the first pipeline run to be slow (model downloads + local inference). Keep
`ARXIV_MAX_RESULTS` small (default 10) until you've watched a full run complete.

## Tests

```bash
cd backend
.venv\Scripts\python.exe -m pytest -q
```

On Windows, stop any locally running `uvicorn`/backend process before running tests — a
concurrently running process that has the embedding model loaded can cause a file-lock
conflict when pytest tries to load it too (see `tests/conftest.py` for details).

## Architecture

See [BUILD_JOURNAL.md](BUILD_JOURNAL.md) for the phase-by-phase build log.
