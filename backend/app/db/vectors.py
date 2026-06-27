from datetime import datetime, timedelta, timezone

from qdrant_client import QdrantClient
from qdrant_client.http import models as qm

from app.config import settings

COLLECTION = "items"

_client: QdrantClient | None = None


def get_client() -> QdrantClient:
    global _client
    if _client is None:
        if settings.QDRANT_INMEMORY:
            _client = QdrantClient(location=":memory:")
        else:
            _client = QdrantClient(url=settings.QDRANT_URL)
    return _client


def ensure_collection(vector_size: int) -> None:
    client = get_client()
    existing = [c.name for c in client.get_collections().collections]
    if COLLECTION not in existing:
        client.create_collection(
            collection_name=COLLECTION,
            vectors_config=qm.VectorParams(size=vector_size, distance=qm.Distance.COSINE),
        )


def upsert_vectors(ids: list[str], vectors: list[list[float]], payloads: list[dict]) -> None:
    client = get_client()
    client.upsert(
        collection_name=COLLECTION,
        points=[
            qm.PointStruct(id=_to_point_id(i), vector=v, payload={**p, "item_id": i})
            for i, v, p in zip(ids, vectors, payloads)
        ],
    )


def search(vector: list[float], top_k: int = 10, since: datetime | None = None) -> list[dict]:
    client = get_client()
    query_filter = None
    if since is not None:
        query_filter = qm.Filter(
            must=[qm.FieldCondition(key="published_at", range=qm.DatetimeRange(gte=since))]
        )
    results = client.query_points(
        collection_name=COLLECTION, query=vector, limit=top_k, query_filter=query_filter,
        with_payload=True,
    ).points
    return [{"item_id": r.payload.get("item_id"), "score": r.score} for r in results]


def get_vector(item_id: str) -> list[float] | None:
    client = get_client()
    points = client.retrieve(collection_name=COLLECTION, ids=[_to_point_id(item_id)], with_vectors=True)
    if not points:
        return None
    return points[0].vector


def _to_point_id(item_id: str) -> str:
    return item_id
