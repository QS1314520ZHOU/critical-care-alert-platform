"""M9 AI 决策支持 API 测试。"""

import pytest
from httpx import ASGITransport, AsyncClient

from ccalert.api.app import create_app

pytestmark = pytest.mark.api


@pytest.fixture()
def app():
    import os

    os.environ["CCALERT_DEMO_MODE"] = "true"
    application = create_app()
    yield application
    os.environ.pop("CCALERT_DEMO_MODE", None)


@pytest.fixture()
async def client(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


HEADERS = {
    "X-Demo-Actor-Id": "test-actor",
    "X-Demo-Org-Id": "org-test",
    "X-Demo-Facility-Id": "fac-test",
}


# ------------------------------------------------------------------
# Model CRUD
# ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_register_model(client):
    resp = await client.post(
        "/api/v1/ai/models",
        json={
            "model_name": "Test LLM",
            "model_type": "llm",
            "version": "1.0",
            "description": "Test model",
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["model_name"] == "Test LLM"
    assert data["model_type"] == "llm"
    assert data["status"] == "registered"
    assert data["model_id"].startswith("aim-")


@pytest.mark.asyncio
async def test_list_models(client):
    # Create a model first
    await client.post(
        "/api/v1/ai/models",
        json={"model_name": "M1", "model_type": "ml", "version": "1.0"},
        headers=HEADERS,
    )
    resp = await client.get("/api/v1/ai/models", headers=HEADERS)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_count"] >= 1
    assert len(data["items"]) >= 1


@pytest.mark.asyncio
async def test_get_model(client):
    create_resp = await client.post(
        "/api/v1/ai/models",
        json={"model_name": "M2", "model_type": "hybrid", "version": "2.0"},
        headers=HEADERS,
    )
    model_id = create_resp.json()["model_id"]
    resp = await client.get(f"/api/v1/ai/models/{model_id}", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["model_id"] == model_id


@pytest.mark.asyncio
async def test_activate_model(client):
    create_resp = await client.post(
        "/api/v1/ai/models",
        json={"model_name": "M3", "model_type": "llm", "version": "1.0"},
        headers=HEADERS,
    )
    model_id = create_resp.json()["model_id"]
    resp = await client.post(f"/api/v1/ai/models/{model_id}/activate", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["status"] == "active"


@pytest.mark.asyncio
async def test_deprecate_model(client):
    create_resp = await client.post(
        "/api/v1/ai/models",
        json={"model_name": "M4", "model_type": "ml", "version": "1.0"},
        headers=HEADERS,
    )
    model_id = create_resp.json()["model_id"]
    await client.post(f"/api/v1/ai/models/{model_id}/activate", headers=HEADERS)
    resp = await client.post(f"/api/v1/ai/models/{model_id}/deprecate", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["status"] == "deprecated"


@pytest.mark.asyncio
async def test_get_nonexistent_model(client):
    resp = await client.get("/api/v1/ai/models/nonexistent", headers=HEADERS)
    assert resp.status_code == 404


# ------------------------------------------------------------------
# Inference
# ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_create_inference(client):
    # Create model first
    model_resp = await client.post(
        "/api/v1/ai/models",
        json={"model_name": "InfModel", "model_type": "llm", "version": "1.0"},
        headers=HEADERS,
    )
    model_id = model_resp.json()["model_id"]

    resp = await client.post(
        "/api/v1/ai/inference",
        json={
            "model_id": model_id,
            "model_version": "1.0",
            "input_snapshot": {"vitals": {"hr": 120}},
            "patient_id": "p-001",
            "encounter_id": "e-001",
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["model_id"] == model_id
    assert data["status"] == "completed"
    assert data["confidence"] > 0
    assert data["result_id"].startswith("airr-")


@pytest.mark.asyncio
async def test_list_inference_results(client):
    # Create model + inference
    model_resp = await client.post(
        "/api/v1/ai/models",
        json={"model_name": "ListModel", "model_type": "ml", "version": "1.0"},
        headers=HEADERS,
    )
    model_id = model_resp.json()["model_id"]
    await client.post(
        "/api/v1/ai/inference",
        json={"model_id": model_id, "model_version": "1.0", "patient_id": "p-002"},
        headers=HEADERS,
    )

    resp = await client.get("/api/v1/ai/inference", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["total_count"] >= 1


@pytest.mark.asyncio
async def test_fail_inference(client):
    model_resp = await client.post(
        "/api/v1/ai/models",
        json={"model_name": "FailModel", "model_type": "llm", "version": "1.0"},
        headers=HEADERS,
    )
    model_id = model_resp.json()["model_id"]

    # Create inference request directly via service

    # Use the API to create then fail
    create_resp = await client.post(
        "/api/v1/ai/inference",
        json={"model_id": model_id, "model_version": "1.0"},
        headers=HEADERS,
    )
    request_id = create_resp.json()["request_id"]

    resp = await client.post(
        f"/api/v1/ai/inference/{request_id}/fail",
        json={"reason": "timeout"},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "failed"


# ------------------------------------------------------------------
# Human Confirmation
# ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_confirm_ai_output(client):
    model_resp = await client.post(
        "/api/v1/ai/models",
        json={"model_name": "ConfModel", "model_type": "llm", "version": "1.0"},
        headers=HEADERS,
    )
    model_id = model_resp.json()["model_id"]
    infer_resp = await client.post(
        "/api/v1/ai/inference",
        json={"model_id": model_id, "model_version": "1.0"},
        headers=HEADERS,
    )
    result_id = infer_resp.json()["result_id"]

    resp = await client.post(
        f"/api/v1/ai/inference/results/{result_id}/confirm",
        json={"is_agree": True, "comment": "Looks correct"},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "confirmed"
    assert resp.json()["is_agree"] is True


@pytest.mark.asyncio
async def test_reject_ai_output(client):
    model_resp = await client.post(
        "/api/v1/ai/models",
        json={"model_name": "RejModel", "model_type": "ml", "version": "1.0"},
        headers=HEADERS,
    )
    model_id = model_resp.json()["model_id"]
    infer_resp = await client.post(
        "/api/v1/ai/inference",
        json={"model_id": model_id, "model_version": "1.0"},
        headers=HEADERS,
    )
    result_id = infer_resp.json()["result_id"]

    resp = await client.post(
        f"/api/v1/ai/inference/results/{result_id}/confirm",
        json={"is_agree": False, "comment": "Wrong prediction"},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "rejected"


@pytest.mark.asyncio
async def test_override_ai_output(client):
    model_resp = await client.post(
        "/api/v1/ai/models",
        json={"model_name": "OvrModel", "model_type": "llm", "version": "1.0"},
        headers=HEADERS,
    )
    model_id = model_resp.json()["model_id"]
    infer_resp = await client.post(
        "/api/v1/ai/inference",
        json={"model_id": model_id, "model_version": "1.0"},
        headers=HEADERS,
    )
    result_id = infer_resp.json()["result_id"]

    resp = await client.post(
        f"/api/v1/ai/inference/results/{result_id}/override",
        json={
            "override_prediction": {"risk_level": "high"},
            "comment": "Clinician override",
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "overridden"


@pytest.mark.asyncio
async def test_list_pending_confirmations(client):
    resp = await client.get("/api/v1/ai/confirmations/pending", headers=HEADERS)
    assert resp.status_code == 200
    assert "items" in resp.json()


# ------------------------------------------------------------------
# Degradation
# ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_record_degradation(client):
    model_resp = await client.post(
        "/api/v1/ai/models",
        json={"model_name": "DegModel", "model_type": "llm", "version": "1.0"},
        headers=HEADERS,
    )
    model_id = model_resp.json()["model_id"]

    resp = await client.post(
        "/api/v1/ai/degradation",
        json={
            "model_id": model_id,
            "reason": "API timeout",
            "triggered_by": "timeout",
            "fallback_strategy": "rule_based",
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert resp.json()["reason"] == "API timeout"


@pytest.mark.asyncio
async def test_get_degradation_history(client):
    model_resp = await client.post(
        "/api/v1/ai/models",
        json={"model_name": "HistModel", "model_type": "ml", "version": "1.0"},
        headers=HEADERS,
    )
    model_id = model_resp.json()["model_id"]

    # Record a degradation
    await client.post(
        "/api/v1/ai/degradation",
        json={"model_id": model_id, "reason": "Error 1"},
        headers=HEADERS,
    )

    resp = await client.get(f"/api/v1/ai/degradation/{model_id}", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["total_count"] >= 1
