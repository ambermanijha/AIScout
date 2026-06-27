import os
import tempfile

# Common Windows-only torch/MKL OpenMP duplicate-library workaround; cheap
# insurance even though the actual crash chased down below turned out to
# have a different root cause.
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

os.environ["QDRANT_INMEMORY"] = "true"
os.environ["EMBED_DEVICE"] = "cpu"
os.environ["SQLITE_PATH"] = os.path.join(tempfile.mkdtemp(prefix="aiscout_test_"), "test.db")

import pytest

from app.config import settings
from app.db import sqlite as db

settings.QDRANT_INMEMORY = True
settings.EMBED_DEVICE = "cpu"

# Load the real embedding model once, up front. The actual crash this avoided
# was a Windows file-lock conflict from a separately running `uvicorn` dev
# server holding the same model's cache files open -- loading here doesn't
# fix that conflict by itself, but it surfaces a clear failure at collection
# time instead of a cryptic access violation mid-test. Don't run pytest while
# a dev server with the embedding model already loaded is also running.
from app.llm.client import get_embed_model  # noqa: E402

get_embed_model()


@pytest.fixture(autouse=True)
def fresh_db():
    db.close_conn()
    if os.path.exists(settings.sqlite_full_path):
        os.remove(settings.sqlite_full_path)
    db.migrate()
    yield


@pytest.fixture(autouse=True)
def fresh_qdrant_client():
    import app.db.vectors as vectors
    vectors._client = None
    yield
