"""Tests de bout en bout image vers résultat structuré."""

from application.backend.main import health


def test_health_returns_ok():
    assert health() == {"status": "ok"}
