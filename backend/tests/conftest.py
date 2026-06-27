import os
import tempfile

os.environ["QDRANT_INMEMORY"] = "true"
os.environ["EMBED_DEVICE"] = "cpu"
os.environ["SQLITE_PATH"] = os.path.join(tempfile.mkdtemp(prefix="aiscout_test_"), "test.db")

import pytest

from app.config import settings
from app.db import sqlite as db

settings.QDRANT_INMEMORY = True
settings.EMBED_DEVICE = "cpu"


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
