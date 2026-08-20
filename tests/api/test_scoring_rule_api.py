"""Scoring Rule API 测试。"""

from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from ccalert.api.app import create_app


@pytest.fixture
def app():
    return create_app()


@pytest.fixture
async def client(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


# ---------------------------------------------------------------------------
# CRUD
# ---------------------------------------------------------------------------


class TestScoringRuleApi:
    @pytest.mark.asyncio
    async def test_create_and_get_rule(self, client):
        res = await client.post(
            "/api/v1/scoring-rules",
            json={
                "rule_name": "经典 SOFA",
                "rule_type": "sofa",
                "score_system": "sofa_classic",
                "description": "1996 SOFA 评分",
            },
        )
        assert res.status_code == 200
        data = res.json()
        assert data["rule_name"] == "经典 SOFA"
        assert data["version"] == 1
        assert data["lifecycle_status"] == "draft"
        rule_id = data["rule_id"]

        # Get
        res2 = await client.get(f"/api/v1/scoring-rules/{rule_id}")
        assert res2.status_code == 200
        assert res2.json()["rule_id"] == rule_id

    @pytest.mark.asyncio
    async def test_list_rules(self, client):
        await client.post(
            "/api/v1/scoring-rules",
            json={
                "rule_name": "SOFA",
                "rule_type": "sofa",
                "score_system": "sofa",
            },
        )
        await client.post(
            "/api/v1/scoring-rules",
            json={
                "rule_name": "NEWS2",
                "rule_type": "news2",
                "score_system": "news2",
            },
        )
        res = await client.get("/api/v1/scoring-rules")
        assert res.status_code == 200
        assert res.json()["total_count"] == 2

    @pytest.mark.asyncio
    async def test_create_empty_name_422(self, client):
        res = await client.post(
            "/api/v1/scoring-rules",
            json={
                "rule_name": "",
                "rule_type": "sofa",
                "score_system": "sofa",
            },
        )
        assert res.status_code == 422

    @pytest.mark.asyncio
    async def test_get_nonexistent_404(self, client):
        res = await client.get("/api/v1/scoring-rules/nonexistent")
        assert res.status_code == 404


# ---------------------------------------------------------------------------
# Versioning
# ---------------------------------------------------------------------------


class TestVersioning:
    @pytest.mark.asyncio
    async def test_create_new_version(self, client):
        res = await client.post(
            "/api/v1/scoring-rules",
            json={
                "rule_name": "SOFA",
                "rule_type": "sofa",
                "score_system": "sofa",
            },
        )
        rule_id = res.json()["rule_id"]

        res2 = await client.post(f"/api/v1/scoring-rules/{rule_id}/versions", json={})
        assert res2.status_code == 200
        assert res2.json()["version"] == 2

    @pytest.mark.asyncio
    async def test_list_versions(self, client):
        res = await client.post(
            "/api/v1/scoring-rules",
            json={
                "rule_name": "SOFA",
                "rule_type": "sofa",
                "score_system": "sofa",
            },
        )
        rule_id = res.json()["rule_id"]
        await client.post(f"/api/v1/scoring-rules/{rule_id}/versions", json={})

        res2 = await client.get(f"/api/v1/scoring-rules/{rule_id}/versions")
        assert res2.status_code == 200
        assert len(res2.json()) == 2


# ---------------------------------------------------------------------------
# Lifecycle transitions
# ---------------------------------------------------------------------------


class TestTransitions:
    @pytest.mark.asyncio
    async def test_transition_happy_path(self, client):
        res = await client.post(
            "/api/v1/scoring-rules",
            json={
                "rule_name": "SOFA",
                "rule_type": "sofa",
                "score_system": "sofa",
            },
        )
        rule_id = res.json()["rule_id"]
        version = res.json()["version"]

        # DRAFT -> VALIDATING
        res2 = await client.post(
            f"/api/v1/scoring-rules/{rule_id}/versions/{version}/transition",
            json={
                "target_status": "validating",
            },
        )
        assert res2.status_code == 200
        assert res2.json()["lifecycle_status"] == "validating"

    @pytest.mark.asyncio
    async def test_invalid_transition_422(self, client):
        res = await client.post(
            "/api/v1/scoring-rules",
            json={
                "rule_name": "SOFA",
                "rule_type": "sofa",
                "score_system": "sofa",
            },
        )
        rule_id = res.json()["rule_id"]
        version = res.json()["version"]

        # DRAFT -> ACTIVE (invalid)
        res2 = await client.post(
            f"/api/v1/scoring-rules/{rule_id}/versions/{version}/transition",
            json={
                "target_status": "active",
            },
        )
        assert res2.status_code == 422

    @pytest.mark.asyncio
    async def test_reject(self, client):
        res = await client.post(
            "/api/v1/scoring-rules",
            json={
                "rule_name": "SOFA",
                "rule_type": "sofa",
                "score_system": "sofa",
            },
        )
        rule_id = res.json()["rule_id"]
        version = res.json()["version"]

        res2 = await client.post(
            f"/api/v1/scoring-rules/{rule_id}/versions/{version}/transition",
            json={
                "target_status": "rejected",
                "comment": "不合格",
            },
        )
        assert res2.status_code == 200
        assert res2.json()["lifecycle_status"] == "rejected"
        assert res2.json()["rejection_reason"] == "不合格"


# ---------------------------------------------------------------------------
# Approvals
# ---------------------------------------------------------------------------


class TestApprovals:
    @pytest.mark.asyncio
    async def test_approvals_recorded(self, client):
        res = await client.post(
            "/api/v1/scoring-rules",
            json={
                "rule_name": "SOFA",
                "rule_type": "sofa",
                "score_system": "sofa",
            },
        )
        rule_id = res.json()["rule_id"]
        version = res.json()["version"]

        await client.post(
            f"/api/v1/scoring-rules/{rule_id}/versions/{version}/transition",
            json={
                "target_status": "validating",
            },
        )

        res2 = await client.get(f"/api/v1/scoring-rules/{rule_id}/approvals")
        assert res2.status_code == 200
        assert len(res2.json()) >= 1


# ---------------------------------------------------------------------------
# Gold Standard
# ---------------------------------------------------------------------------


class TestGoldStandard:
    @pytest.mark.asyncio
    async def test_create_and_list_gold_case(self, client):
        res = await client.post(
            "/api/v1/scoring-rules/gold-standard/cases",
            json={
                "rule_id": "rule-001",
                "expected_score": 12.0,
                "expected_severity": "critical",
                "description": "典型脓毒症",
            },
        )
        assert res.status_code == 200

        res2 = await client.get("/api/v1/scoring-rules/gold-standard/cases?rule_id=rule-001")
        assert res2.status_code == 200
        assert len(res2.json()) == 1
