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
    fx._history_cache.clear()
    yield
    fx._snapshot_cache.clear()
    fx._history_cache.clear()


@pytest.fixture(autouse=True)
def _fresh_source_caches():
    """MAS answers and unknown-ticker marks are cached for minutes (B9); tests must not see each other's."""
    from app.services import intelligence
    from app.services import yahoo_finance as yf_service

    intelligence._mas_cache.clear()
    yf_service._not_found_cache.clear()
    yield
    intelligence._mas_cache.clear()
    yf_service._not_found_cache.clear()
