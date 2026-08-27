import os
from pathlib import Path

os.environ.setdefault("TESTING", "1")
TEST_DB = Path("/tmp/maryward-test.db")
os.environ["DATABASE_PATH"] = str(TEST_DB)
if TEST_DB.exists():
    TEST_DB.unlink()

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as test_client:
        yield test_client
