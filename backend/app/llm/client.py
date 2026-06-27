import json
import re
import sys

import httpx
from sentence_transformers import SentenceTransformer

from app.config import settings

_embed_model: SentenceTransformer | None = None


def get_embed_model() -> SentenceTransformer:
    global _embed_model
    if _embed_model is None:
        device = settings.EMBED_DEVICE
        try:
            _embed_model = SentenceTransformer(settings.EMBED_MODEL, device=device)
        except Exception:
            _embed_model = SentenceTransformer(settings.EMBED_MODEL, device="cpu")
    return _embed_model


def embedding_dim() -> int:
    return get_embed_model().get_sentence_embedding_dimension()


def embed(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    model = get_embed_model()
    vecs = model.encode(texts, normalize_embeddings=True, convert_to_numpy=True)
    return vecs.tolist()


def _ollama_chat(system: str, user: str, model: str, json_mode: bool = False) -> str:
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "stream": False,
        "options": {"num_ctx": settings.LLM_NUM_CTX},
    }
    if json_mode:
        payload["format"] = "json"
    resp = httpx.post(
        f"{settings.OLLAMA_BASE_URL}/api/chat",
        json=payload,
        timeout=settings.LLM_TIMEOUT_S,
    )
    resp.raise_for_status()
    data = resp.json()
    return data["message"]["content"]


def chat(system: str, user: str, model: str) -> str:
    return _ollama_chat(system, user, model, json_mode=False)


_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


def _strip_fences(text: str) -> str:
    return _FENCE_RE.sub("", text).strip()


def chat_json(system: str, user: str, model: str, schema_hint: str = "") -> dict:
    full_user = user if not schema_hint else f"{user}\n\n{schema_hint}"
    raw = _ollama_chat(system, full_user, model, json_mode=True)
    try:
        return json.loads(_strip_fences(raw))
    except json.JSONDecodeError:
        retry_user = full_user + "\n\nReturn ONLY valid JSON."
        raw2 = _ollama_chat(system, retry_user, model, json_mode=True)
        return json.loads(_strip_fences(raw2))


def check_ollama_ready() -> None:
    try:
        resp = httpx.get(f"{settings.OLLAMA_BASE_URL}/api/tags", timeout=10)
        resp.raise_for_status()
    except Exception as e:
        print(
            f"ERROR: cannot reach Ollama at {settings.OLLAMA_BASE_URL}. "
            f"Make sure `ollama serve` is running. ({e})",
            file=sys.stderr,
        )
        raise SystemExit(1)

    raw_names = {m["name"] for m in resp.json().get("models", [])}
    names = raw_names | {n.removesuffix(":latest") for n in raw_names}
    missing = [m for m in (settings.SUMMARY_MODEL, settings.CRITIC_MODEL) if m not in names]
    if missing:
        for m in missing:
            print(f"ERROR: model '{m}' is not pulled. Run: ollama pull {m}", file=sys.stderr)
        raise SystemExit(1)
