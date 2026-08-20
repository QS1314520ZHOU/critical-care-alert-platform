"""M10 质量与运营分析 API 测试。"""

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
# Quality Indicators
# ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_create_indicator(client):
    resp = await client.post(
        "/api/v1/quality/indicators",
        json={
            "indicator_type": "mortality",
            "name": "ICU Mortality Rate",
            "value": 12.5,
            "target_value": 10.0,
            "unit": "%",
            "period": "monthly",
            "department_code": "ICU",
            "numerator": 25,
            "denominator": 200,
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["indicator_type"] == "mortality"
    assert data["name"] == "ICU Mortality Rate"
    assert data["value"] == 12.5
    assert data["indicator_id"].startswith("qi-")


@pytest.mark.asyncio
async def test_list_indicators(client):
    await client.post(
        "/api/v1/quality/indicators",
        json={"indicator_type": "response_time", "name": "Response Time"},
        headers=HEADERS,
    )
    resp = await client.get("/api/v1/quality/indicators", headers=HEADERS)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_count"] >= 1
    assert len(data["items"]) >= 1


@pytest.mark.asyncio
async def test_get_indicator(client):
    create_resp = await client.post(
        "/api/v1/quality/indicators",
        json={"indicator_type": "false_positive_rate", "name": "FP Rate"},
        headers=HEADERS,
    )
    indicator_id = create_resp.json()["indicator_id"]
    resp = await client.get(f"/api/v1/quality/indicators/{indicator_id}", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["indicator_id"] == indicator_id


@pytest.mark.asyncio
async def test_update_indicator(client):
    create_resp = await client.post(
        "/api/v1/quality/indicators",
        json={"indicator_type": "sla_compliance", "name": "SLA Rate", "value": 80.0},
        headers=HEADERS,
    )
    indicator_id = create_resp.json()["indicator_id"]
    resp = await client.put(
        f"/api/v1/quality/indicators/{indicator_id}",
        json={"name": "Updated SLA Rate", "value": 90.0},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert resp.json()["name"] == "Updated SLA Rate"
    assert resp.json()["value"] == 90.0


@pytest.mark.asyncio
async def test_get_nonexistent_indicator(client):
    resp = await client.get("/api/v1/quality/indicators/nonexistent", headers=HEADERS)
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_list_indicators_with_filter(client):
    await client.post(
        "/api/v1/quality/indicators",
        json={"indicator_type": "mortality", "department_code": "ICU"},
        headers=HEADERS,
    )
    await client.post(
        "/api/v1/quality/indicators",
        json={"indicator_type": "response_time", "department_code": "ER"},
        headers=HEADERS,
    )
    resp = await client.get(
        "/api/v1/quality/indicators",
        params={"indicator_type": "mortality"},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    for item in resp.json()["items"]:
        assert item["indicator_type"] == "mortality"


# ------------------------------------------------------------------
# SLA Metrics
# ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_create_sla_metric(client):
    resp = await client.post(
        "/api/v1/quality/sla-metrics",
        json={
            "metric_name": "ICU SLA",
            "sla_target_minutes": 15.0,
            "department_code": "ICU",
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["metric_name"] == "ICU SLA"
    assert data["sla_target_minutes"] == 15.0
    assert data["metric_id"].startswith("slam-")


@pytest.mark.asyncio
async def test_list_sla_metrics(client):
    await client.post(
        "/api/v1/quality/sla-metrics",
        json={"metric_name": "ER SLA"},
        headers=HEADERS,
    )
    resp = await client.get("/api/v1/quality/sla-metrics", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["total_count"] >= 1


@pytest.mark.asyncio
async def test_get_sla_metric(client):
    create_resp = await client.post(
        "/api/v1/quality/sla-metrics",
        json={"metric_name": "Detail SLA"},
        headers=HEADERS,
    )
    metric_id = create_resp.json()["metric_id"]
    resp = await client.get(f"/api/v1/quality/sla-metrics/{metric_id}", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["metric_id"] == metric_id


@pytest.mark.asyncio
async def test_get_nonexistent_sla_metric(client):
    resp = await client.get("/api/v1/quality/sla-metrics/nonexistent", headers=HEADERS)
    assert resp.status_code == 404


# ------------------------------------------------------------------
# Rule Effect Analysis
# ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_create_rule_effect(client):
    resp = await client.post(
        "/api/v1/quality/rule-effect",
        json={
            "rule_id": "rule-sofa-001",
            "rule_version": "1.0",
            "rule_name": "SOFA Score Rule",
            "total_evaluations": 1000,
            "total_events_generated": 150,
            "true_positives": 120,
            "false_positives": 30,
            "true_negatives": 800,
            "false_negatives": 50,
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["rule_id"] == "rule-sofa-001"
    assert data["total_evaluations"] == 1000
    assert data["analysis_id"].startswith("rea-")
    # Check computed metrics
    assert data["sensitivity"] == pytest.approx(120 / 170)
    assert data["specificity"] == pytest.approx(800 / 830)
    assert data["ppv"] == pytest.approx(120 / 150)
    assert data["npv"] == pytest.approx(800 / 850)


@pytest.mark.asyncio
async def test_list_rule_effects(client):
    await client.post(
        "/api/v1/quality/rule-effect",
        json={"rule_id": "r1", "rule_version": "1.0"},
        headers=HEADERS,
    )
    resp = await client.get("/api/v1/quality/rule-effect", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["total_count"] >= 1


@pytest.mark.asyncio
async def test_list_rule_effects_filter_by_rule(client):
    await client.post(
        "/api/v1/quality/rule-effect",
        json={"rule_id": "r-filter-a", "rule_version": "1.0"},
        headers=HEADERS,
    )
    await client.post(
        "/api/v1/quality/rule-effect",
        json={"rule_id": "r-filter-b", "rule_version": "1.0"},
        headers=HEADERS,
    )
    resp = await client.get(
        "/api/v1/quality/rule-effect",
        params={"rule_id": "r-filter-a"},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    for item in resp.json()["items"]:
        assert item["rule_id"] == "r-filter-a"


# ------------------------------------------------------------------
# False Positive Analysis
# ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_create_false_positive(client):
    resp = await client.post(
        "/api/v1/quality/false-positive",
        json={
            "false_positive_count": 45,
            "false_positive_rate": 0.15,
            "missed_event_count": 3,
            "missed_event_rate": 0.02,
            "dismissed_as_fp": 30,
            "cancelled_data_error": 15,
            "data_error_events": 10,
            "missing_data_events": 5,
            "top_fp_reasons": [{"reason": "Stable patient", "count": 20}],
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["false_positive_count"] == 45
    assert data["analysis_id"].startswith("fpa-")
    assert len(data["top_fp_reasons"]) == 1


@pytest.mark.asyncio
async def test_list_false_positives(client):
    await client.post(
        "/api/v1/quality/false-positive",
        json={"false_positive_count": 10},
        headers=HEADERS,
    )
    resp = await client.get("/api/v1/quality/false-positive", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["total_count"] >= 1


# ------------------------------------------------------------------
# Department Comparison
# ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_create_department_comparison(client):
    resp = await client.post(
        "/api/v1/quality/department-comparison",
        json={
            "departments": [
                {"code": "ICU", "name": "ICU", "event_count": 50},
                {"code": "ER", "name": "ER", "event_count": 30},
            ],
            "sort_by": "event_count",
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["departments"]) == 2
    assert data["sort_by"] == "event_count"
    assert data["comparison_id"].startswith("dcm-")


@pytest.mark.asyncio
async def test_list_department_comparisons(client):
    await client.post(
        "/api/v1/quality/department-comparison",
        json={"departments": [{"code": "ICU"}]},
        headers=HEADERS,
    )
    resp = await client.get("/api/v1/quality/department-comparison", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["total_count"] >= 1


# ------------------------------------------------------------------
# Operation Reports
# ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_create_report(client):
    resp = await client.post(
        "/api/v1/quality/reports",
        json={
            "report_type": "comprehensive",
            "period": "monthly",
            "total_events": 500,
            "open_events": 20,
            "resolved_events": 480,
            "avg_resolution_minutes": 25.0,
            "sla_compliance_rate": 0.92,
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["report_type"] == "comprehensive"
    assert data["total_events"] == 500
    assert data["report_id"].startswith("opr-")


@pytest.mark.asyncio
async def test_list_reports(client):
    await client.post(
        "/api/v1/quality/reports",
        json={"report_type": "sla"},
        headers=HEADERS,
    )
    resp = await client.get("/api/v1/quality/reports", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["total_count"] >= 1


@pytest.mark.asyncio
async def test_get_report(client):
    create_resp = await client.post(
        "/api/v1/quality/reports",
        json={"report_type": "quality", "total_events": 100},
        headers=HEADERS,
    )
    report_id = create_resp.json()["report_id"]
    resp = await client.get(f"/api/v1/quality/reports/{report_id}", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["report_id"] == report_id


@pytest.mark.asyncio
async def test_get_nonexistent_report(client):
    resp = await client.get("/api/v1/quality/reports/nonexistent", headers=HEADERS)
    assert resp.status_code == 404


# ------------------------------------------------------------------
# Dashboard
# ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_dashboard_empty(client):
    resp = await client.get("/api/v1/quality/dashboard", headers=HEADERS)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_indicators"] == 0
    assert data["total_sla_metrics"] == 0
    assert data["total_reports"] == 0


@pytest.mark.asyncio
async def test_dashboard_with_data(client):
    await client.post(
        "/api/v1/quality/indicators",
        json={"indicator_type": "mortality", "name": "Mortality"},
        headers=HEADERS,
    )
    await client.post(
        "/api/v1/quality/sla-metrics",
        json={"metric_name": "SLA", "sla_target_minutes": 30.0},
        headers=HEADERS,
    )
    await client.post(
        "/api/v1/quality/reports",
        json={"total_events": 100, "resolved_events": 80},
        headers=HEADERS,
    )
    resp = await client.get("/api/v1/quality/dashboard", headers=HEADERS)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_indicators"] >= 1
    assert data["total_sla_metrics"] >= 1
    assert data["total_reports"] >= 1
    assert data["total_events"] >= 100
    assert data["total_resolved_events"] >= 80


# ------------------------------------------------------------------
# Unauthorized (no demo mode)
# ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_unauthorized_without_demo_mode(app):
    import os

    os.environ.pop("CCALERT_DEMO_MODE", None)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        resp = await c.get("/api/v1/quality/dashboard", headers=HEADERS)
    assert resp.status_code == 401
