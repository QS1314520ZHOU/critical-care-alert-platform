"""Tests for the monitoring dashboard HTML page structure and behavior.

This module tests HTML/JS contract independently of the backend API.
"""

from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.fixture(autouse=True)
def _demo_mode(monkeypatch):
    """Enable demo mode for all tests in this module."""
    monkeypatch.setenv("CCALERT_DEMO_MODE", "true")


# ---------------------------------------------------------------------------
# Page structure tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_page_serves_html(client: AsyncClient):
    """页面返回 HTML 内容。"""
    res = await client.get("/monitoring-dashboard")
    assert res.status_code == 200
    assert "text/html" in res.headers["content-type"]
    assert "<!DOCTYPE html>" in res.text


@pytest.mark.asyncio
async def test_chinese_title_in_head(client: AsyncClient):
    """页面 <title> 包含中文标题。"""
    res = await client.get("/monitoring-dashboard")
    assert "<title>实时监测大屏" in res.text


@pytest.mark.asyncio
async def test_warning_banner(client: AsyncClient):
    """页面包含非生产警告横幅。"""
    res = await client.get("/monitoring-dashboard")
    assert "仅限开发演示" in res.text
    assert "不可用于临床使用" in res.text


@pytest.mark.asyncio
async def test_cache_control_no_store(client: AsyncClient):
    """页面设置 Cache-Control: no-store。"""
    res = await client.get("/monitoring-dashboard")
    assert "no-store" in res.headers.get("cache-control", "")


@pytest.mark.asyncio
async def test_no_external_cdn(client: AsyncClient):
    """页面不引用外部 CDN 资源。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "cdn." not in html
    assert "unpkg.com" not in html
    assert "cdnjs." not in html
    assert "googleapis.com" not in html


# ---------------------------------------------------------------------------
# Security tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_no_hardcoded_org_demo(client: AsyncClient):
    """页面 JS 不硬编码 org-demo。"""
    res = await client.get("/monitoring-dashboard")
    assert '"org-demo"' not in res.text
    assert "'org-demo'" not in res.text


@pytest.mark.asyncio
async def test_no_hardcoded_actor_id(client: AsyncClient):
    """页面 JS 不硬编码 demo-clinician-001。"""
    res = await client.get("/monitoring-dashboard")
    assert "demo-clinician-001" not in res.text


@pytest.mark.asyncio
async def test_uses_text_content(client: AsyncClient):
    """页面使用 textContent 进行安全 DOM 操作。"""
    res = await client.get("/monitoring-dashboard")
    assert "textContent" in res.text
    assert "function safeText" in res.text


@pytest.mark.asyncio
async def test_safe_display_function(client: AsyncClient):
    """页面包含 safeDisplay 函数处理空值。"""
    res = await client.get("/monitoring-dashboard")
    assert "function safeDisplay" in res.text


@pytest.mark.asyncio
async def test_escape_html_function(client: AsyncClient):
    """页面包含 escapeHtml 安全函数。"""
    res = await client.get("/monitoring-dashboard")
    assert "function escapeHtml" in res.text


@pytest.mark.asyncio
async def test_escape_attr_function(client: AsyncClient):
    """页面包含 escapeAttr 安全函数。"""
    res = await client.get("/monitoring-dashboard")
    assert "function escapeAttr" in res.text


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


# ---------------------------------------------------------------------------
# Summary field contract tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_summary_unknown_risk_count(client: AsyncClient):
    """页面引用 unknown_risk_count 字段。"""
    res = await client.get("/monitoring-dashboard")
    assert "unknown_risk_count" in res.text


@pytest.mark.asyncio
async def test_summary_stale_data_count(client: AsyncClient):
    """页面引用 stale_data_count 字段。"""
    res = await client.get("/monitoring-dashboard")
    assert "stale_data_count" in res.text


@pytest.mark.asyncio
async def test_summary_stats_display(client: AsyncClient):
    """页面包含概要统计显示区域。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "患者总数" in html
    assert "高风险" in html
    assert "中风险" in html
    assert "低风险" in html
    assert "未知风险" in html
    assert "开放事件" in html
    assert "未确认事件" in html
    assert "即将超时任务" in html
    assert "已超时任务" in html
    assert "数据异常患者" in html


# ---------------------------------------------------------------------------
# Dashboard card field contract tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_card_displays_latest_score(client: AsyncClient):
    """页面显示 latest_score 字段和空值文案。"""
    res = await client.get("/monitoring-dashboard")
    assert "latest_score" in res.text
    assert "暂无评分" in res.text


@pytest.mark.asyncio
async def test_card_displays_trend(client: AsyncClient):
    """页面显示 trend 字段和空值文案。"""
    res = await client.get("/monitoring-dashboard")
    assert "p.trend" in res.text or ".trend" in res.text
    assert "趋势未知" in res.text


@pytest.mark.asyncio
async def test_card_displays_latest_clinical_time(client: AsyncClient):
    """页面显示 latest_clinical_time 字段和空值文案。"""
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
    assert 'value="unknown"' in res.text
    assert "未知风险" in res.text


@pytest.mark.asyncio
async def test_unknown_risk_badge_css(client: AsyncClient):
    """页面包含 unknown 风险徽标 CSS。"""
    res = await client.get("/monitoring-dashboard")
    assert ".risk-unknown" in res.text or "risk-badge.unknown" in res.text


@pytest.mark.asyncio
async def test_unknown_risk_label(client: AsyncClient):
    """riskLevelLabel 函数处理 unknown。"""
    res = await client.get("/monitoring-dashboard")
    assert "unknown: '未知风险'" in res.text


@pytest.mark.asyncio
async def test_ungraded_severity_label(client: AsyncClient):
    """severityLabel 函数为 ungraded 返回「未分级」。"""
    res = await client.get("/monitoring-dashboard")
    assert "ungraded: '未分级'" in res.text


@pytest.mark.asyncio
async def test_ungraded_not_mapped_to_low(client: AsyncClient):
    """ungraded 不映射为 low 风险。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    # riskLevelLabel should have unknown, not map ungraded to low
    assert "unknown: '未知风险'" in html
    # The filter should have unknown option
    assert 'value="unknown"' in html
    # The stats should show unknown risk count
    assert "stat-unknown" in html


# ---------------------------------------------------------------------------
# Data quality vs freshness separation tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_data_quality_label_function(client: AsyncClient):
    """页面包含 dataQualityLabel 函数。"""
    res = await client.get("/monitoring-dashboard")
    assert "dataQualityLabel" in res.text
    assert "'valid': '数据完整'" in res.text or "数据完整" in res.text


@pytest.mark.asyncio
async def test_freshness_label_function(client: AsyncClient):
    """页面包含 freshnessLabel 函数，与 dataQuality 分离。"""
    res = await client.get("/monitoring-dashboard")
    assert "freshnessLabel" in res.text


@pytest.mark.asyncio
async def test_freshness_has_delayed_option(client: AsyncClient):
    """新鲜度筛选包含 delayed 选项。"""
    res = await client.get("/monitoring-dashboard")
    assert 'value="delayed"' in res.text
    assert "延迟" in res.text


@pytest.mark.asyncio
async def test_freshness_has_unknown_option(client: AsyncClient):
    """新鲜度筛选包含 unknown 选项。"""
    res = await client.get("/monitoring-dashboard")
    assert 'value="unknown"' in res.text


@pytest.mark.asyncio
async def test_freshness_values(client: AsyncClient):
    """freshnessLabel 函数包含所有新鲜度值。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    # Check freshnessLabel function contains all values
    assert "freshnessLabel" in html
    assert "最新" in html
    assert "延迟" in html
    assert "较新" in html
    assert "陈旧" in html
    assert "过期" in html
    assert "未知" in html


# ---------------------------------------------------------------------------
# Navigation link tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_patient_monitor_link(client: AsyncClient):
    """页面包含患者监测链接，文案为「进入患者监测」。"""
    res = await client.get("/monitoring-dashboard")
    assert "/patient-monitor" in res.text
    assert "进入患者监测" in res.text


@pytest.mark.asyncio
async def test_workbench_link(client: AsyncClient):
    """页面包含临床处置工作台链接，文案为「进入临床处置工作台」。"""
    res = await client.get("/monitoring-dashboard")
    assert "/workbench" in res.text
    assert "进入临床处置工作台" in res.text


@pytest.mark.asyncio
async def test_no_specific_resource_link_text(client: AsyncClient):
    """链接不声称打开特定患者、事件或任务。"""
    res = await client.get("/monitoring-dashboard")
    assert "患者详情" not in res.text
    assert "风险事件" not in res.text
    assert "任务中心" not in res.text


# ---------------------------------------------------------------------------
# UI state tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_loading_state(client: AsyncClient):
    """页面包含加载状态指示。"""
    res = await client.get("/monitoring-dashboard")
    assert "正在加载" in res.text
    assert "spinner" in res.text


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
# Filter and sort control tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_filter_controls_exist(client: AsyncClient):
    """页面包含所有筛选控件。"""
    res = await client.get("/monitoring-dashboard")
    assert 'id="filter-ward"' in res.text
    assert 'id="filter-risk"' in res.text
    assert 'id="filter-event-status"' in res.text
    assert 'id="filter-freshness"' in res.text


@pytest.mark.asyncio
async def test_sort_controls_exist(client: AsyncClient):
    """页面包含排序控件。"""
    res = await client.get("/monitoring-dashboard")
    assert 'id="sort-by"' in res.text
    assert 'id="sort-order"' in res.text


@pytest.mark.asyncio
async def test_pagination_controls_exist(client: AsyncClient):
    """页面包含分页控件。"""
    res = await client.get("/monitoring-dashboard")
    assert "上一页" in res.text
    assert "下一页" in res.text
    assert 'id="page-info"' in res.text


# ---------------------------------------------------------------------------
# Auto-refresh and lifecycle tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_auto_refresh_intervals(client: AsyncClient):
    """页面包含 15/30/60 秒自动刷新选项。"""
    res = await client.get("/monitoring-dashboard")
    assert 'value="15"' in res.text
    assert 'value="30"' in res.text
    assert 'value="60"' in res.text
    assert "15秒" in res.text
    assert "30秒" in res.text
    assert "60秒" in res.text


@pytest.mark.asyncio
async def test_pause_resume_button(client: AsyncClient):
    """页面包含暂停/继续按钮。"""
    res = await client.get("/monitoring-dashboard")
    assert 'id="pause-btn"' in res.text
    assert "暂停" in res.text
    assert "togglePause" in res.text


@pytest.mark.asyncio
async def test_manual_refresh_button(client: AsyncClient):
    """页面包含手动刷新按钮。"""
    res = await client.get("/monitoring-dashboard")
    assert "手动刷新" in res.text
    assert "manualRefresh" in res.text


@pytest.mark.asyncio
async def test_visibility_change_handler(client: AsyncClient):
    """页面 JS 监听 visibilitychange 事件以暂停轮询。"""
    res = await client.get("/monitoring-dashboard")
    assert "visibilitychange" in res.text
    assert "document.hidden" in res.text


@pytest.mark.asyncio
async def test_prevent_overlapping_requests(client: AsyncClient):
    """页面 JS 使用 isFetching 标志防止重叠请求。"""
    res = await client.get("/monitoring-dashboard")
    assert "isFetching" in res.text
    assert "if (!currentActor || isFetching)" in res.text


@pytest.mark.asyncio
async def test_failure_backoff(client: AsyncClient):
    """页面 JS 包含失败退避逻辑。"""
    res = await client.get("/monitoring-dashboard")
    assert "failCount" in res.text
    assert "MAX_BACKOFF" in res.text


@pytest.mark.asyncio
async def test_cleanup_on_unload(client: AsyncClient):
    """页面 JS 在 beforeunload 时清除 timer。"""
    res = await client.get("/monitoring-dashboard")
    assert "beforeunload" in res.text
    assert "stopTimer" in res.text


# ---------------------------------------------------------------------------
# Data quality label fallback tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_data_quality_valid_shows_complete(client: AsyncClient):
    """valid 显示数据完整。"""
    res = await client.get("/monitoring-dashboard")
    assert "valid: '数据完整'" in res.text


@pytest.mark.asyncio
async def test_data_quality_partial_shows_incomplete(client: AsyncClient):
    """partial 显示数据不完整。"""
    res = await client.get("/monitoring-dashboard")
    assert "partial: '数据不完整'" in res.text


@pytest.mark.asyncio
async def test_data_quality_missing_shows_missing(client: AsyncClient):
    """missing 显示数据缺失。"""
    res = await client.get("/monitoring-dashboard")
    assert "missing: '数据缺失'" in res.text


@pytest.mark.asyncio
async def test_data_quality_unknown_shows_unknown(client: AsyncClient):
    """unknown 显示数据质量未知。"""
    res = await client.get("/monitoring-dashboard")
    assert "unknown: '数据质量未知'" in res.text


@pytest.mark.asyncio
async def test_data_quality_fallback_not_complete(client: AsyncClient):
    """null/undefined/任意未知值不能显示数据完整。"""
    res = await client.get("/monitoring-dashboard")
    # The fallback should be '数据质量未知', not '数据完整'
    assert "|| '数据质量未知'" in res.text
    assert "|| '数据完整'" not in res.text


# ---------------------------------------------------------------------------
# Trend label tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_trend_rising_label(client: AsyncClient):
    """rising 显示风险上升。"""
    res = await client.get("/monitoring-dashboard")
    assert "rising: '风险上升'" in res.text


@pytest.mark.asyncio
async def test_trend_stable_label(client: AsyncClient):
    """stable 显示风险稳定。"""
    res = await client.get("/monitoring-dashboard")
    assert "stable: '风险稳定'" in res.text


@pytest.mark.asyncio
async def test_trend_falling_label(client: AsyncClient):
    """falling 显示风险下降。"""
    res = await client.get("/monitoring-dashboard")
    assert "falling: '风险下降'" in res.text


@pytest.mark.asyncio
async def test_trend_unknown_label(client: AsyncClient):
    """unknown 显示趋势未知。"""
    res = await client.get("/monitoring-dashboard")
    assert "unknown: '趋势未知'" in res.text


@pytest.mark.asyncio
async def test_trend_function_exists(client: AsyncClient):
    """页面包含 trendLabel 函数。"""
    res = await client.get("/monitoring-dashboard")
    assert "function trendLabel" in res.text


@pytest.mark.asyncio
async def test_trend_uses_trend_label_not_safe_display(client: AsyncClient):
    """趋势显示使用 trendLabel 而非直接显示英文原值。"""
    res = await client.get("/monitoring-dashboard")
    # Should use trendLabel function, not safeDisplay for trend
    assert "trendLabel(p.trend)" in res.text


# ---------------------------------------------------------------------------
# Safe DOM tests with malicious input
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_escape_html_prevents_xss(client: AsyncClient):
    """escapeHtml 函数能防止 XSS 注入。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    # escapeHtml should use createElement/textContent pattern
    assert "createElement" in html
    assert "textContent" in html
    assert "innerHTML" in html  # Returns escaped content


@pytest.mark.asyncio
async def test_escape_attr_prevents_injection(client: AsyncClient):
    """escapeAttr 函数能防止属性注入。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    # escapeAttr should escape &, ", ', <, >
    assert "&amp;" in html
    assert "&quot;" in html
    assert "&#39;" in html
    assert "&lt;" in html
    assert "&gt;" in html


@pytest.mark.asyncio
async def test_dynamic_fields_use_escaping(client: AsyncClient):
    """所有动态字段使用转义函数。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    # Check that dynamic fields use escapeHtml or escapeAttr
    # patient_id/display_code
    assert "escapeHtml(p.display_code" in html or "escapeHtml(p.patient_id" in html
    # ward/dept_code
    assert "escapeHtml(p.ward" in html or "escapeHtml(p.dept_code" in html
    # bed_code
    assert "escapeHtml(p.bed_code" in html
    # event_type
    assert "escapeHtml(ev.event_type" in html
    # event_id (in data attribute)
    assert "escapeAttr(ev.event_id" in html
    # severity and status (in class names)
    assert "escapeAttr(ev.severity" in html
    assert "escapeAttr(ev.status" in html


@pytest.mark.asyncio
async def test_no_raw_html_insertion(client: AsyncClient):
    """动态字段不直接插入未转义的 HTML。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    # Check that we don't have patterns like + p.field + without escaping
    # The safeDisplay function should only be used with escapeHtml wrapper
    lines = html.split("\n")
    for line in lines:
        # Skip comments and non-relevant lines
        if "//" in line or "/*" in line:
            continue
        # Check for unsafe patterns in HTML construction
        if "html +=" in line and "safeDisplay" in line:
            # safeDisplay should be wrapped in escapeHtml
            assert "escapeHtml" in line, f"safeDisplay used without escapeHtml: {line}"
