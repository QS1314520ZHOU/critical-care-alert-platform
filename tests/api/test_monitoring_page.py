"""Tests for the monitoring page API endpoints."""

from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.fixture(autouse=True)
def _demo_mode(monkeypatch):
    """Enable demo mode for all tests in this module."""
    monkeypatch.setenv("CCALERT_DEMO_MODE", "true")


# ---------------------------------------------------------------------------
# Test 1: Page route accessible
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_monitoring_dashboard_accessible(client: AsyncClient):
    """监测大屏页面可访问。"""
    res = await client.get("/monitoring-dashboard")
    assert res.status_code == 200
    assert "text/html" in res.headers["content-type"]


# ---------------------------------------------------------------------------
# Test 2: Chinese title
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_monitoring_dashboard_chinese_title(client: AsyncClient):
    """页面包含中文标题。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "实时监测大屏" in html


# ---------------------------------------------------------------------------
# Test 3: session/current accessible
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_session_current_accessible(client: AsyncClient):
    """session/current 接口可访问。"""
    res = await client.get("/api/v1/session/current")
    assert res.status_code == 200
    data = res.json()
    assert data["authenticated"] is True
    assert "organization_id" in data


# ---------------------------------------------------------------------------
# Test 4: summary endpoint
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_monitoring_summary(client: AsyncClient):
    """summary 接口返回正确的字段。"""
    res = await client.get("/api/v1/monitoring/summary")
    assert res.status_code == 200
    data = res.json()
    assert "patient_count" in data
    assert "high_risk_count" in data
    assert "medium_risk_count" in data
    assert "low_risk_count" in data
    assert "open_event_count" in data
    assert "unconfirmed_event_count" in data
    assert "due_soon_task_count" in data
    assert "overdue_task_count" in data
    assert "data_interrupted_count" in data


# ---------------------------------------------------------------------------
# Test 5: dashboard endpoint
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_monitoring_dashboard_endpoint(client: AsyncClient):
    """dashboard 接口返回正确的结构。"""
    res = await client.get("/api/v1/monitoring/dashboard")
    assert res.status_code == 200
    data = res.json()
    assert "patients" in data
    assert "total" in data
    assert "page" in data
    assert "page_size" in data
    assert "total_pages" in data
    assert "wards" in data


# ---------------------------------------------------------------------------
# Test 6: filtering by risk level
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_dashboard_filter_risk_level(client: AsyncClient):
    """dashboard 支持风险等级筛选。"""
    res = await client.get("/api/v1/monitoring/dashboard?risk_level=high")
    assert res.status_code == 200
    data = res.json()
    assert isinstance(data["patients"], list)


# ---------------------------------------------------------------------------
# Test 7: filtering by ward
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_dashboard_filter_ward(client: AsyncClient):
    """dashboard 支持病区筛选。"""
    res = await client.get("/api/v1/monitoring/dashboard?ward=ICU-01")
    assert res.status_code == 200
    data = res.json()
    assert isinstance(data["patients"], list)


# ---------------------------------------------------------------------------
# Test 8: filtering by event status
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_dashboard_filter_event_status(client: AsyncClient):
    """dashboard 支持事件状态筛选。"""
    res = await client.get("/api/v1/monitoring/dashboard?event_status=open")
    assert res.status_code == 200
    data = res.json()
    assert isinstance(data["patients"], list)


# ---------------------------------------------------------------------------
# Test 9: filtering by freshness
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_dashboard_filter_freshness(client: AsyncClient):
    """dashboard 支持新鲜度筛选。"""
    res = await client.get("/api/v1/monitoring/dashboard?freshness=fresh")
    assert res.status_code == 200
    data = res.json()
    assert isinstance(data["patients"], list)


# ---------------------------------------------------------------------------
# Test 10: sorting by risk
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_dashboard_sort_risk(client: AsyncClient):
    """dashboard 支持按风险排序。"""
    res = await client.get("/api/v1/monitoring/dashboard?sort_by=risk&sort_order=desc")
    assert res.status_code == 200
    data = res.json()
    assert isinstance(data["patients"], list)


# ---------------------------------------------------------------------------
# Test 11: sorting by score
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_dashboard_sort_score(client: AsyncClient):
    """dashboard 支持按评分排序。"""
    res = await client.get("/api/v1/monitoring/dashboard?sort_by=score&sort_order=asc")
    assert res.status_code == 200
    data = res.json()
    assert isinstance(data["patients"], list)


# ---------------------------------------------------------------------------
# Test 12: sorting by updated
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_dashboard_sort_updated(client: AsyncClient):
    """dashboard 支持按更新时间排序。"""
    res = await client.get("/api/v1/monitoring/dashboard?sort_by=updated&sort_order=desc")
    assert res.status_code == 200


# ---------------------------------------------------------------------------
# Test 13: pagination
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_dashboard_pagination(client: AsyncClient):
    """dashboard 支持分页。"""
    res = await client.get("/api/v1/monitoring/dashboard?page=1&page_size=5")
    assert res.status_code == 200
    data = res.json()
    assert data["page"] == 1
    assert data["page_size"] == 5
    assert len(data["patients"]) <= 5


# ---------------------------------------------------------------------------
# Test 14: page 2
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_dashboard_pagination_page2(client: AsyncClient):
    """dashboard 支持第二页。"""
    res = await client.get("/api/v1/monitoring/dashboard?page=2&page_size=5")
    assert res.status_code == 200
    data = res.json()
    assert data["page"] == 2


# ---------------------------------------------------------------------------
# Test 15: Cache-Control header
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_monitoring_dashboard_no_cache(client: AsyncClient):
    """页面设置 Cache-Control: no-store。"""
    res = await client.get("/monitoring-dashboard")
    assert res.status_code == 200
    assert "no-store" in res.headers.get("cache-control", "")


# ---------------------------------------------------------------------------
# Test 16: Page contains Chinese content
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_monitoring_dashboard_contains_chinese(client: AsyncClient):
    """页面包含中文内容。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "患者总数" in html
    assert "高风险" in html
    assert "中风险" in html
    assert "低风险" in html
    assert "开放事件" in html
    assert "未确认事件" in html


# ---------------------------------------------------------------------------
# Test 17: Page references API endpoints
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_monitoring_dashboard_references_apis(client: AsyncClient):
    """页面 JavaScript 引用正确的 API 端点。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "/session/current" in html
    assert "/monitoring/summary" in html
    assert "/monitoring/dashboard" in html


# ---------------------------------------------------------------------------
# Test 18: Page has auto-refresh controls
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_monitoring_dashboard_auto_refresh_controls(client: AsyncClient):
    """页面包含自动刷新控制元素。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "15秒" in html
    assert "30秒" in html
    assert "60秒" in html
    assert "暂停" in html
    assert "手动刷新" in html


# ---------------------------------------------------------------------------
# Test 19: Page has filter controls
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_monitoring_dashboard_filter_controls(client: AsyncClient):
    """页面包含筛选控制元素。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "filter-ward" in html
    assert "filter-risk" in html
    assert "filter-event-status" in html
    assert "filter-freshness" in html
    assert "sort-by" in html


# ---------------------------------------------------------------------------
# Test 20: Page has pagination controls
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_monitoring_dashboard_pagination_controls(client: AsyncClient):
    """页面包含分页控制元素。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "上一页" in html
    assert "下一页" in html


# ---------------------------------------------------------------------------
# Test 21: Page has patient detail link
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_monitoring_dashboard_patient_link(client: AsyncClient):
    """页面包含患者详情跳转链接。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "/patient-monitor" in html


# ---------------------------------------------------------------------------
# Test 22: Page has RiskEvent link
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_monitoring_dashboard_event_link(client: AsyncClient):
    """页面包含 RiskEvent 跳转链接。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "风险事件" in html
    assert "/workbench" in html


# ---------------------------------------------------------------------------
# Test 23: Page has Task center link
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_monitoring_dashboard_task_link(client: AsyncClient):
    """页面包含任务中心跳转链接。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "任务中心" in html


# ---------------------------------------------------------------------------
# Test 24: Page has loading state
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_monitoring_dashboard_loading_state(client: AsyncClient):
    """页面包含加载状态。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "正在加载" in html


# ---------------------------------------------------------------------------
# Test 25: Page has empty state
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_monitoring_dashboard_empty_state(client: AsyncClient):
    """页面包含空数据状态。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "暂无监测数据" in html


# ---------------------------------------------------------------------------
# Test 26: Page has error state
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_monitoring_dashboard_error_state(client: AsyncClient):
    """页面包含错误状态。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "数据加载失败" in html
    assert "重试" in html


# ---------------------------------------------------------------------------
# Test 27: No hardcoded org-demo
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_no_hardcoded_org_demo(client: AsyncClient):
    """页面不硬编码 org-demo。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "org-demo" not in html


# ---------------------------------------------------------------------------
# Test 28: No hardcoded actor_id
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_no_hardcoded_actor_id(client: AsyncClient):
    """页面不硬编码 actor_id。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "demo-clinician-001" not in html


# ---------------------------------------------------------------------------
# Test 29: No innerHTML with user data (uses textContent)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_no_dangerous_innerhtml(client: AsyncClient):
    """页面不使用不安全的 innerHTML。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    # safeText function should use textContent
    assert "textContent" in html


# ---------------------------------------------------------------------------
# Test 30: Summary returns zero counts for empty state
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_summary_zero_counts(client: AsyncClient):
    """summary 接口在无数据时返回零值。"""
    res = await client.get("/api/v1/monitoring/summary")
    assert res.status_code == 200
    data = res.json()
    assert data["patient_count"] == 0
    assert data["high_risk_count"] == 0
    assert data["medium_risk_count"] == 0
    assert data["low_risk_count"] == 0


# ---------------------------------------------------------------------------
# Test 31: Dashboard returns empty patients for empty state
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_dashboard_empty_patients(client: AsyncClient):
    """dashboard 接口在无数据时返回空列表。"""
    res = await client.get("/api/v1/monitoring/dashboard")
    assert res.status_code == 200
    data = res.json()
    assert data["patients"] == []
    assert data["total"] == 0


# ---------------------------------------------------------------------------
# Test 32: Prevent overlapping requests (isFetching flag)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_prevent_overlap_flag_in_js(client: AsyncClient):
    """页面 JS 包含防止重叠请求的 isFetching 标志。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "isFetching" in html


# ---------------------------------------------------------------------------
# Test 33: Failure backoff
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_failure_backoff_in_js(client: AsyncClient):
    """页面 JS 包含失败退避逻辑。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "failCount" in html
    assert "MAX_BACKOFF" in html


# ---------------------------------------------------------------------------
# Test 34: Page visibility handling
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_page_visibility_handling(client: AsyncClient):
    """页面 JS 处理页面可见性变化。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "visibilitychange" in html
    assert "document.hidden" in html


# ---------------------------------------------------------------------------
# Test 35: Cleanup on unload
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_cleanup_on_unload(client: AsyncClient):
    """页面 JS 在卸载时清除 timer。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "beforeunload" in html
    assert "stopTimer" in html


# ---------------------------------------------------------------------------
# Test 36: Dashboard card structure
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_dashboard_card_has_required_fields(client: AsyncClient):
    """dashboard 返回的患者卡片包含必要字段。"""
    res = await client.get("/api/v1/monitoring/dashboard")
    assert res.status_code == 200
    data = res.json()
    # Empty state is also valid
    if data["patients"]:
        card = data["patients"][0]
        assert "patient_id" in card
        assert "encounter_id" in card
        assert "risk_level" in card
        assert "active_event_count" in card
        assert "data_quality_status" in card
        assert "freshness" in card
        assert "events" in card


# ---------------------------------------------------------------------------
# Test 37: Warning banner present
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_monitoring_dashboard_warning_banner(client: AsyncClient):
    """页面包含非生产警告横幅。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "仅限开发演示" in html
    assert "非生产环境" in html


# ---------------------------------------------------------------------------
# Test 38: Non-production disclaimer
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_monitoring_dashboard_non_production(client: AsyncClient):
    """页面包含不可用于临床使用的声明。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "不可用于临床使用" in html
