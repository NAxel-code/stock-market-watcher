import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client() -> TestClient:
    """Provide a TestClient instance for the FastAPI app."""
    return TestClient(app)


@pytest.fixture(autouse=True)
def _fresh_fx_snapshot():
    """The FX snapshot is cached for 60 s; a test that mocks Yahoo must not leak its legs into the next."""
    from app.services import fx

    fx._snapshot_cache.clear()
    yield
    fx._snapshot_cache.clear()
