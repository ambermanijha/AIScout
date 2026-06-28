from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field


class Item(BaseModel):
    id: str
    source: Literal["arxiv", "huggingface", "leaderboard"]
    title: str
    body: str
    url: str
    published_at: datetime
    raw_meta: dict = Field(default_factory=dict)
    embedding_id: Optional[str] = None


class Event(BaseModel):
    id: str
    title: str
    summary: str
    summary_model: str
    faithfulness_score: Optional[float] = None
    faithfulness_flags: list[str] = Field(default_factory=list)
    interest_score: float = 0.0
    interest_reason: str = ""
    topics: list[str] = Field(default_factory=list)
    item_ids: list[str] = Field(default_factory=list)
    created_at: datetime
    shown: bool = False
    source_url: Optional[str] = None
    published_at: Optional[datetime] = None


class Node(BaseModel):
    id: str
    type: Literal["model", "org", "benchmark", "paper", "dataset", "person"]
    name: str
    canonical_name: str
    first_seen: datetime


class Edge(BaseModel):
    id: str
    src_node_id: str
    dst_node_id: str
    relation: str
    event_id: str
    created_at: datetime


class ChatRequest(BaseModel):
    message: str
    history: list[dict] = Field(default_factory=list)


class ChatResponse(BaseModel):
    answer: str
    cited_event_ids: list[str] = Field(default_factory=list)


class RetrievalPlan(BaseModel):
    date_range: Optional[tuple[str, str]] = None
    topics: list[str] = Field(default_factory=list)
    entities: list[str] = Field(default_factory=list)
    semantic_query: str = ""


class EventDetail(BaseModel):
    event: Event
    sources: list[Item] = Field(default_factory=list)
    nodes: list[Node] = Field(default_factory=list)


class PipelineRunResult(BaseModel):
    events_created: int
    items_ingested: int
    sources_ok: list[str]
    sources_failed: list[str]
