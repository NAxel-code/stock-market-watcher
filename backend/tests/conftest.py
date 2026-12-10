import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client() -> TestClient:
    """Provide a TestClient instance for the FastAPI app."""
    return TestClient(app)


@pytest.fixture
def as_admin():
    """Act as a signed-in admin, for tests of what an admin endpoint does rather than who may call it."""
    from app.core.security import require_admin

    app.dependency_overrides[require_admin] = lambda: {"id": "admin", "email": "admin@stockpulse.test", "role": "admin"}
    yield
    app.dependency_overrides.pop(require_admin, None)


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
    """MAS answers and unknown-ticker marks are cached for minutes (B9); tests must not see each other's.
    Nor the universe rows market_layers keeps for 5 minutes (CPU3)."""
    from app.services import intelligence, market_layers
    from app.services import yahoo_finance as yf_service

    intelligence._mas_cache.clear()
    yf_service._not_found_cache.clear()
    market_layers._rows_cache.clear()
    yield
    intelligence._mas_cache.clear()
    yf_service._not_found_cache.clear()
    market_layers._rows_cache.clear()
