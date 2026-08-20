"""Tests for operational endpoints: readiness, liveness, metrics."""

from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("CCALERT_DEMO_MODE", "true")


@pytest.fixture()
def client() -> TestClient:
    from ccalert.api.app import create_app
    return TestClient(create_app())


def test_readiness(client: TestClient) -> None:
    resp = client.get("/api/v1/ops/ready")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ready"


def test_liveness(client: TestClient) -> None:
    resp = client.get("/api/v1/ops/alive")
    assert resp.status_code == 200
    assert resp.json()["status"] == "alive"


def test_metrics(client: TestClient) -> None:
    resp = client.get("/api/v1/ops/metrics")
    assert resp.status_code == 200
    data = resp.json()
    assert "uptime_seconds" in data
    assert "storage_backend" in data
    assert data["storage_backend"] == "memory"


def test_existing_health(client: TestClient) -> None:
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    data = resp.json()
    assert "service" in data or "status" in data
