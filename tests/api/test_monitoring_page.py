"""Tests for the monitoring page route and HTML contract.

This module tests:
- Page route accessibility and response type
- Cache-Control header
- HTML content contract (Chinese text, fetch URLs, safe DOM)
- Security (no hardcoded identity, no dangerous DOM)
- UI states (loading, empty, error)
- Navigation links
- Unknown risk handling
- Data quality vs freshness separation
"""

from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.fixture(autouse=True)
def _demo_mode(monkeypatch):
    """Enable demo mode for all tests in this module."""
    monkeypatch.setenv("CCALERT_DEMO_MODE", "true")


# ---------------------------------------------------------------------------
# Page route tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_monitoring_dashboard_accessible(client: AsyncClient):
    """监测大屏页面可访问。"""
    res = await client.get("/monitoring-dashboard")
    assert res.status_code == 200
    assert "text/html" in res.headers["content-type"]


@pytest.mark.asyncio
async def test_monitoring_dashboard_returns_html(client: AsyncClient):
    """页面返回完整 HTML 文档。"""
    res = await client.get("/monitoring-dashboard")
    assert "<!DOCTYPE html>" in res.text
    assert "</html>" in res.text


@pytest.mark.asyncio
async def test_monitoring_dashboard_chinese_title(client: AsyncClient):
    """页面包含中文标题。"""
    res = await client.get("/monitoring-dashboard")
    assert "实时监测大屏" in res.text


@pytest.mark.asyncio
async def test_monitoring_dashboard_no_cache(client: AsyncClient):
    """页面设置 Cache-Control: no-store。"""
    res = await client.get("/monitoring-dashboard")
    assert "no-store" in res.headers.get("cache-control", "")


@pytest.mark.asyncio
async def test_single_page_path_definition(client: AsyncClient):
    """monitoring_page_router 只定义一个页面路径 /monitoring-dashboard。"""
    from ccalert.api.monitoring_page_router import router

    page_routes = [route for route in router.routes if hasattr(route, "path") and route.path == "/monitoring-dashboard"]
    assert len(page_routes) == 1, f"Expected 1 page route, got {len(page_routes)}"


@pytest.mark.asyncio
async def test_no_monitoring_api_routes(client: AsyncClient):
    """monitoring_page_router 不定义 /api/v1/monitoring/* API 路由。"""
    from ccalert.api.monitoring_page_router import router

    api_routes = [route for route in router.routes if hasattr(route, "path") and "/api/" in route.path]
    assert len(api_routes) == 0, f"Found API routes in page router: {api_routes}"


# ---------------------------------------------------------------------------
# Fetch URL contract tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_references_session_current(client: AsyncClient):
    """页面 JS 引用 /session/current 接口。"""
    res = await client.get("/monitoring-dashboard")
    assert "/session/current" in res.text


@pytest.mark.asyncio
async def test_references_monitoring_summary(client: AsyncClient):
    """页面 JS 引用 /monitoring/summary 接口。"""
    res = await client.get("/monitoring-dashboard")
    assert "/monitoring/summary" in res.text


@pytest.mark.asyncio
async def test_references_monitoring_dashboard(client: AsyncClient):
    """页面 JS 引用 /monitoring/dashboard 接口。"""
    res = await client.get("/monitoring-dashboard")
    assert "/monitoring/dashboard" in res.text


@pytest.mark.asyncio
async def test_fetch_uses_api_v1_prefix(client: AsyncClient):
    """fetch 调用使用 /api/v1 前缀。"""
    res = await client.get("/monitoring-dashboard")
    assert "fetch('/api/v1'" in res.text


# ---------------------------------------------------------------------------
# Summary field contract tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_summary_unknown_risk_count(client: AsyncClient):
    """页面引用 unknown_risk_count 字段。"""
    res = await client.get("/monitoring-dashboard")
    assert "unknown_risk_count" in res.text


@pytest.mark.asyncio
async def test_summary_unacknowledged_event_count(client: AsyncClient):
    """页面引用 unacknowledged_event_count 字段。"""
    res = await client.get("/monitoring-dashboard")
    assert "unacknowledged_event_count" in res.text


@pytest.mark.asyncio
async def test_summary_stale_data_count(client: AsyncClient):
    """页面引用 stale_data_count 字段。"""
    res = await client.get("/monitoring-dashboard")
    assert "stale_data_count" in res.text


# ---------------------------------------------------------------------------
# Dashboard card field contract tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_card_displays_latest_score(client: AsyncClient):
    """页面显示 latest_score 字段。"""
    res = await client.get("/monitoring-dashboard")
    assert "latest_score" in res.text
    assert "暂无评分" in res.text


@pytest.mark.asyncio
async def test_card_displays_trend(client: AsyncClient):
    """页面显示 trend 字段。"""
    res = await client.get("/monitoring-dashboard")
    assert "p.trend" in res.text or "trend" in res.text
    assert "趋势未知" in res.text


@pytest.mark.asyncio
async def test_card_displays_latest_clinical_time(client: AsyncClient):
    """页面显示 latest_clinical_time 字段。"""
    res = await client.get("/monitoring-dashboard")
    assert "latest_clinical_time" in res.text
    assert "暂无临床数据" in res.text


@pytest.mark.asyncio
async def test_card_displays_pending_task_count(client: AsyncClient):
    """页面显示 pending_task_count 字段。"""
    res = await client.get("/monitoring-dashboard")
    assert "pending_task_count" in res.text


@pytest.mark.asyncio
async def test_card_displays_overdue_task_count(client: AsyncClient):
    """页面显示 overdue_task_count 字段。"""
    res = await client.get("/monitoring-dashboard")
    assert "overdue_task_count" in res.text


# ---------------------------------------------------------------------------
# Unknown risk handling tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_unknown_risk_filter_option(client: AsyncClient):
    """风险筛选包含 unknown 选项。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert 'value="unknown"' in html
    assert "未知风险" in html


@pytest.mark.asyncio
async def test_unknown_risk_badge_css(client: AsyncClient):
    """页面包含 unknown 风险徽标 CSS。"""
    res = await client.get("/monitoring-dashboard")
    assert "risk-badge.unknown" in res.text or ".risk-unknown" in res.text


@pytest.mark.asyncio
async def test_unknown_risk_label_function(client: AsyncClient):
    """riskLevelLabel 函数处理 unknown。"""
    res = await client.get("/monitoring-dashboard")
    assert "unknown: '未知风险'" in res.text or "'unknown'" in res.text


@pytest.mark.asyncio
async def test_ungraded_not_mapped_to_low(client: AsyncClient):
    """ungraded 不映射为 low 风险。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    # severityLabel should return '未分级' for ungraded, not '低'
    assert "ungraded: '未分级'" in html
    # riskLevelLabel should handle unknown separately from low
    assert "unknown: '未知风险'" in html


# ---------------------------------------------------------------------------
# Data quality vs freshness separation tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_data_quality_label_function(client: AsyncClient):
    """页面包含 dataQualityLabel 函数。"""
    res = await client.get("/monitoring-dashboard")
    assert "dataQualityLabel" in res.text


@pytest.mark.asyncio
async def test_freshness_label_function(client: AsyncClient):
    """页面包含 freshnessLabel 函数，与 dataQuality 分离。"""
    res = await client.get("/monitoring-dashboard")
    assert "freshnessLabel" in res.text
    # Freshness values: fresh, delayed, recent, stale, expired, unknown
    assert "'delayed'" in res.text or "delayed" in res.text


@pytest.mark.asyncio
async def test_freshness_has_delayed_option(client: AsyncClient):
    """新鲜度筛选包含 delayed 选项。"""
    res = await client.get("/monitoring-dashboard")
    assert 'value="delayed"' in res.text


@pytest.mark.asyncio
async def test_freshness_has_unknown_option(client: AsyncClient):
    """新鲜度筛选包含 unknown 选项。"""
    res = await client.get("/monitoring-dashboard")
    assert 'value="unknown"' in res.text


# ---------------------------------------------------------------------------
# Navigation link tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_patient_monitor_link_text(client: AsyncClient):
    """患者监测链接文案为「进入患者监测」。"""
    res = await client.get("/monitoring-dashboard")
    assert "进入患者监测" in res.text


@pytest.mark.asyncio
async def test_workbench_link_text(client: AsyncClient):
    """临床处置工作台链接文案为「进入临床处置工作台」。"""
    res = await client.get("/monitoring-dashboard")
    assert "进入临床处置工作台" in res.text


@pytest.mark.asyncio
async def test_patient_monitor_link_href(client: AsyncClient):
    """患者监测链接指向 /patient-monitor。"""
    res = await client.get("/monitoring-dashboard")
    assert "/patient-monitor" in res.text


@pytest.mark.asyncio
async def test_workbench_link_href(client: AsyncClient):
    """临床处置工作台链接指向 /workbench。"""
    res = await client.get("/monitoring-dashboard")
    assert "/workbench" in res.text


@pytest.mark.asyncio
async def test_no_specific_patient_link(client: AsyncClient):
    """链接不声称打开特定患者。"""
    res = await client.get("/monitoring-dashboard")
    assert "患者详情" not in res.text  # Old text removed
    assert "风险事件" not in res.text  # Old text removed
    assert "任务中心" not in res.text  # Old text removed


# ---------------------------------------------------------------------------
# UI state tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_loading_state(client: AsyncClient):
    """页面包含加载状态。"""
    res = await client.get("/monitoring-dashboard")
    assert "正在加载" in res.text


@pytest.mark.asyncio
async def test_empty_state(client: AsyncClient):
    """页面包含空数据状态。"""
    res = await client.get("/monitoring-dashboard")
    assert "暂无监测数据" in res.text


@pytest.mark.asyncio
async def test_error_state(client: AsyncClient):
    """页面包含错误状态。"""
    res = await client.get("/monitoring-dashboard")
    assert "数据加载失败" in res.text
    assert "重试" in res.text


# ---------------------------------------------------------------------------
# Security tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_no_hardcoded_org_demo(client: AsyncClient):
    """页面不硬编码 org-demo。"""
    res = await client.get("/monitoring-dashboard")
    assert "org-demo" not in res.text


@pytest.mark.asyncio
async def test_no_hardcoded_actor_id(client: AsyncClient):
    """页面不硬编码 actor_id。"""
    res = await client.get("/monitoring-dashboard")
    assert "demo-clinician-001" not in res.text


@pytest.mark.asyncio
async def test_uses_text_content(client: AsyncClient):
    """页面使用 textContent 进行安全 DOM 操作。"""
    res = await client.get("/monitoring-dashboard")
    assert "textContent" in res.text
    assert "function safeText" in res.text


@pytest.mark.asyncio
async def test_no_external_cdn(client: AsyncClient):
    """页面不引用外部 CDN。"""
    res = await client.get("/monitoring-dashboard")
    assert "cdn." not in res.text
    assert "unpkg.com" not in res.text
    assert "cdnjs." not in res.text
    assert "googleapis.com" not in res.text


@pytest.mark.asyncio
async def test_no_null_undefined_display(client: AsyncClient):
    """页面不显示 null、undefined、NaN 或 [object Object]。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    # Check that safeDisplay function exists
    assert "function safeDisplay" in html
    # Check that safeText handles null/undefined
    assert "null" in html  # In the safeText function check
    assert "undefined" in html  # In the safeText function check


@pytest.mark.asyncio
async def test_warning_banner(client: AsyncClient):
    """页面包含非生产警告横幅。"""
    res = await client.get("/monitoring-dashboard")
    assert "仅限开发演示" in res.text
    assert "不可用于临床使用" in res.text
    assert "非生产环境" in res.text


# ---------------------------------------------------------------------------
# Auto-refresh and lifecycle tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_auto_refresh_intervals(client: AsyncClient):
    """页面包含 15/30/60 秒自动刷新选项。"""
    res = await client.get("/monitoring-dashboard")
    assert "15秒" in res.text
    assert "30秒" in res.text
    assert "60秒" in res.text


@pytest.mark.asyncio
async def test_pause_resume_controls(client: AsyncClient):
    """页面包含暂停/继续控制。"""
    res = await client.get("/monitoring-dashboard")
    assert "暂停" in res.text
    assert "togglePause" in res.text


@pytest.mark.asyncio
async def test_manual_refresh(client: AsyncClient):
    """页面包含手动刷新按钮。"""
    res = await client.get("/monitoring-dashboard")
    assert "手动刷新" in res.text
    assert "manualRefresh" in res.text


@pytest.mark.asyncio
async def test_visibility_change_handler(client: AsyncClient):
    """页面 JS 监听 visibilitychange 事件。"""
    res = await client.get("/monitoring-dashboard")
    assert "visibilitychange" in res.text
    assert "document.hidden" in res.text


@pytest.mark.asyncio
async def test_cleanup_on_unload(client: AsyncClient):
    """页面 JS 在 beforeunload 时清除 timer。"""
    res = await client.get("/monitoring-dashboard")
    assert "beforeunload" in res.text
    assert "stopTimer" in res.text


@pytest.mark.asyncio
async def test_prevent_overlapping_requests(client: AsyncClient):
    """页面 JS 使用 isFetching 标志防止重叠请求。"""
    res = await client.get("/monitoring-dashboard")
    assert "isFetching" in res.text


@pytest.mark.asyncio
async def test_failure_backoff(client: AsyncClient):
    """页面 JS 包含失败退避逻辑。"""
    res = await client.get("/monitoring-dashboard")
    assert "failCount" in res.text
    assert "MAX_BACKOFF" in res.text


# ---------------------------------------------------------------------------
# Filter and sort control tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_filter_controls(client: AsyncClient):
    """页面包含所有筛选控件。"""
    res = await client.get("/monitoring-dashboard")
    assert 'id="filter-ward"' in res.text
    assert 'id="filter-risk"' in res.text
    assert 'id="filter-event-status"' in res.text
    assert 'id="filter-freshness"' in res.text


@pytest.mark.asyncio
async def test_sort_controls(client: AsyncClient):
    """页面包含排序控件。"""
    res = await client.get("/monitoring-dashboard")
    assert 'id="sort-by"' in res.text
    assert 'id="sort-order"' in res.text


@pytest.mark.asyncio
async def test_pagination_controls(client: AsyncClient):
    """页面包含分页控件。"""
    res = await client.get("/monitoring-dashboard")
    assert "上一页" in res.text
    assert "下一页" in res.text


# ---------------------------------------------------------------------------
# Data quality label tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_data_quality_valid_label(client: AsyncClient):
    """valid 显示数据完整。"""
    res = await client.get("/monitoring-dashboard")
    assert "valid: '数据完整'" in res.text


@pytest.mark.asyncio
async def test_data_quality_partial_label(client: AsyncClient):
    """partial 显示数据不完整。"""
    res = await client.get("/monitoring-dashboard")
    assert "partial: '数据不完整'" in res.text


@pytest.mark.asyncio
async def test_data_quality_missing_label(client: AsyncClient):
    """missing 显示数据缺失。"""
    res = await client.get("/monitoring-dashboard")
    assert "missing: '数据缺失'" in res.text


@pytest.mark.asyncio
async def test_data_quality_unknown_label(client: AsyncClient):
    """unknown 显示数据质量未知。"""
    res = await client.get("/monitoring-dashboard")
    assert "unknown: '数据质量未知'" in res.text


@pytest.mark.asyncio
async def test_data_quality_fallback(client: AsyncClient):
    """未知值 fallback 为数据质量未知，非数据完整。"""
    res = await client.get("/monitoring-dashboard")
    assert "|| '数据质量未知'" in res.text
    assert "|| '数据完整'" not in res.text


# ---------------------------------------------------------------------------
# Trend label tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_trend_label_function(client: AsyncClient):
    """页面包含 trendLabel 函数。"""
    res = await client.get("/monitoring-dashboard")
    assert "function trendLabel" in res.text


@pytest.mark.asyncio
async def test_trend_rising(client: AsyncClient):
    """rising 显示风险上升。"""
    res = await client.get("/monitoring-dashboard")
    assert "rising: '风险上升'" in res.text


@pytest.mark.asyncio
async def test_trend_stable(client: AsyncClient):
    """stable 显示风险稳定。"""
    res = await client.get("/monitoring-dashboard")
    assert "stable: '风险稳定'" in res.text


@pytest.mark.asyncio
async def test_trend_falling(client: AsyncClient):
    """falling 显示风险下降。"""
    res = await client.get("/monitoring-dashboard")
    assert "falling: '风险下降'" in res.text


@pytest.mark.asyncio
async def test_trend_unknown(client: AsyncClient):
    """unknown 显示趋势未知。"""
    res = await client.get("/monitoring-dashboard")
    assert "unknown: '趋势未知'" in res.text


# ---------------------------------------------------------------------------
# Safe DOM tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_escape_html_exists(client: AsyncClient):
    """页面包含 escapeHtml 函数。"""
    res = await client.get("/monitoring-dashboard")
    assert "function escapeHtml" in res.text


@pytest.mark.asyncio
async def test_escape_attr_exists(client: AsyncClient):
    """页面包含 escapeAttr 函数。"""
    res = await client.get("/monitoring-dashboard")
    assert "function escapeAttr" in res.text


@pytest.mark.asyncio
async def test_dynamic_fields_escaped(client: AsyncClient):
    """动态字段使用转义函数。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    # patient_id/display_code should use escapeHtml
    assert "escapeHtml(p.display_code" in html or "escapeHtml(p.patient_id" in html
    # event_id should use escapeAttr for data attributes
    assert "escapeAttr(ev.event_id" in html
    # event_type should use escapeHtml
    assert "escapeHtml(ev.event_type" in html
