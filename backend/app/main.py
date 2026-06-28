from contextlib import asynccontextmanager

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.db import sqlite as db
from app.db import vectors
from app.llm.client import check_ollama_ready, embedding_dim
from app.pipeline import run_pipeline
from app.qa.agentic_rag import answer_question
from app.schemas import ChatRequest, ChatResponse, Event, EventDetail, Item, PipelineRunResult

def _scheduled_pipeline_run():
    try:
        result = run_pipeline()
        print(f"[scheduler] pipeline run: {result}")
    except Exception as e:
        print(f"[scheduler] pipeline run failed: {e}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.migrate()
    check_ollama_ready()
    vectors.ensure_collection(embedding_dim())

    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        _scheduled_pipeline_run, "interval", hours=settings.PIPELINE_INTERVAL_HOURS,
        id="pipeline_run", replace_existing=True,
    )
    scheduler.start()
    yield
    scheduler.shutdown(wait=False)


app = FastAPI(title="AIScout", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.post("/pipeline/run", response_model=PipelineRunResult)
def pipeline_run():
    return run_pipeline()


@app.get("/briefing", response_model=list[Event])
def briefing(limit: int = 20, topic: str | None = None, min_faithfulness: float | None = None):
    events = db.get_events(limit=limit, only_unseen=True, topic=topic, min_faithfulness=min_faithfulness)
    return [db.with_source_info(e) for e in events]


@app.get("/events/{event_id}", response_model=EventDetail)
def get_event(event_id: str):
    event = db.get_event(event_id)
    if event is None:
        raise HTTPException(status_code=404, detail="event not found")
    event = db.with_source_info(event)
    sources = [it for it in (db.get_item(iid) for iid in event.item_ids) if it is not None]
    nodes = db.get_nodes_for_event(event_id)
    return EventDetail(event=event, sources=sources, nodes=nodes)


@app.post("/events/{event_id}/seen")
def mark_seen(event_id: str):
    event = db.get_event(event_id)
    if event is None:
        raise HTTPException(status_code=404, detail="event not found")
    db.mark_event_seen(event_id)
    return {"ok": True}


@app.get("/leaderboards", response_model=list[Item])
def leaderboards(limit: int = 20):
    return db.get_items_by_source("leaderboard", limit=limit)


@app.get("/eval/metrics")
def eval_metrics():
    return db.get_eval_metrics()


GRAPH_QUERY_KINDS = {"beats_baseline", "top_orgs", "new_models"}


@app.get("/graph/query")
def graph_query(type: str):
    if type not in GRAPH_QUERY_KINDS:
        raise HTTPException(status_code=400, detail=f"unknown query type, must be one of {sorted(GRAPH_QUERY_KINDS)}")
    return db.query_graph(type)


@app.post("/chat", response_model=ChatResponse)
def chat_endpoint(req: ChatRequest):
    return answer_question(req.message, req.history)
