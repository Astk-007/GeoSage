import pytest

from app import create_app
from config import ProductionConfig


@pytest.mark.parametrize(
    "secret_key",
    [
        None,
        "",
        "short",
        "x" * 31,
        "dev-only-change-me",
        "change-this-to-a-long-random-string",
    ],
)
def test_production_rejects_missing_weak_or_placeholder_secret_key(
        monkeypatch, secret_key):
    monkeypatch.setattr(ProductionConfig, "SECRET_KEY", secret_key)

    with pytest.raises(RuntimeError, match="Production requires"):
        create_app("production")
