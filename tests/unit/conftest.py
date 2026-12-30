import pytest

from src.config import settings


@pytest.fixture(autouse=True)
def clean_settings(monkeypatch):
    """Unit tests must not depend on a developer's local .env file."""
    monkeypatch.setattr(settings, "memory_auth_token", None)
    monkeypatch.setattr(settings, "relevance_floor", 0.3)
    monkeypatch.setattr(settings, "tier1_budget_fraction", 0.5)
