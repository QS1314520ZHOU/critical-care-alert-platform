"""Research API 测试。"""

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


@pytest.mark.asyncio
async def test_create_topic(client):
    resp = await client.post(
        "/api/v1/research/topics",
        json={"title": "ICU 脓毒症预后研究", "description": "研究脓毒症预后因素"},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["title"] == "ICU 脓毒症预后研究"
    assert data["status"] == "draft"
    assert data["topic_id"].startswith("rt-")


@pytest.mark.asyncio
async def test_list_topics(client):
    await client.post(
        "/api/v1/research/topics",
        json={"title": "Test Topic"},
        headers=HEADERS,
    )
    resp = await client.get("/api/v1/research/topics", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["total_count"] >= 1


@pytest.mark.asyncio
async def test_get_topic(client):
    create_resp = await client.post(
        "/api/v1/research/topics",
        json={"title": "Get Topic Test"},
        headers=HEADERS,
    )
    topic_id = create_resp.json()["topic_id"]
    resp = await client.get(f"/api/v1/research/topics/{topic_id}", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["topic_id"] == topic_id


@pytest.mark.asyncio
async def test_activate_topic(client):
    create_resp = await client.post(
        "/api/v1/research/topics",
        json={"title": "Activate Topic"},
        headers=HEADERS,
    )
    topic_id = create_resp.json()["topic_id"]
    resp = await client.post(f"/api/v1/research/topics/{topic_id}/activate", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["status"] == "active"


@pytest.mark.asyncio
async def test_complete_topic(client):
    create_resp = await client.post(
        "/api/v1/research/topics",
        json={"title": "Complete Topic"},
        headers=HEADERS,
    )
    topic_id = create_resp.json()["topic_id"]
    await client.post(f"/api/v1/research/topics/{topic_id}/activate", headers=HEADERS)
    resp = await client.post(f"/api/v1/research/topics/{topic_id}/complete", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["status"] == "completed"


@pytest.mark.asyncio
async def test_delete_topic(client):
    create_resp = await client.post(
        "/api/v1/research/topics",
        json={"title": "Delete Topic"},
        headers=HEADERS,
    )
    topic_id = create_resp.json()["topic_id"]
    resp = await client.delete(f"/api/v1/research/topics/{topic_id}", headers=HEADERS)
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_create_recommendation(client):
    # Create a topic first
    topic_resp = await client.post(
        "/api/v1/research/topics",
        json={"title": "Rec Topic"},
        headers=HEADERS,
    )
    topic_id = topic_resp.json()["topic_id"]
    resp = await client.post(
        "/api/v1/research/recommendations",
        json={
            "topic_id": topic_id,
            "recommendation_type": "topic",
            "title": "脓毒症生物标志物研究",
            "confidence": 0.85,
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert resp.json()["confidence"] == 0.85


@pytest.mark.asyncio
async def test_list_recommendations(client):
    topic_resp = await client.post(
        "/api/v1/research/topics",
        json={"title": "List Rec Topic"},
        headers=HEADERS,
    )
    topic_id = topic_resp.json()["topic_id"]
    await client.post(
        "/api/v1/research/recommendations",
        json={"topic_id": topic_id, "recommendation_type": "method", "title": "Test Rec"},
        headers=HEADERS,
    )
    resp = await client.get(f"/api/v1/research/recommendations/topic/{topic_id}", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["total_count"] >= 1
