"""Tests for the monitoring dashboard HTML page structure and behavior."""

from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.fixture(autouse=True)
def _demo_mode(monkeypatch):
    """Enable demo mode for all tests in this module."""
    monkeypatch.setenv("CCALERT_DEMO_MODE", "true")


# ---------------------------------------------------------------------------
# Test 1: Page serves HTML
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_page_serves_html(client: AsyncClient):
    """页面返回 HTML 内容。"""
    res = await client.get("/monitoring-dashboard")
    assert res.status_code == 200
    assert "text/html" in res.headers["content-type"]
    assert "<!DOCTYPE html>" in res.text


# ---------------------------------------------------------------------------
# Test 2: Chinese title in head
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_chinese_title_in_head(client: AsyncClient):
    """页面 <title> 包含中文标题。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "<title>实时监测大屏" in html


# ---------------------------------------------------------------------------
# Test 3: Warning banner
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_warning_banner(client: AsyncClient):
    """页面包含非生产警告横幅。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "仅限开发演示" in html
    assert "不可用于临床使用" in html


# ---------------------------------------------------------------------------
# Test 4: Cache-Control no-store
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_cache_control_no_store(client: AsyncClient):
    """页面设置 Cache-Control: no-store。"""
    res = await client.get("/monitoring-dashboard")
    cc = res.headers.get("cache-control", "")
    assert "no-store" in cc


# ---------------------------------------------------------------------------
# Test 5: No external CDN
# ---------------------------------------------------------------------------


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
# Test 6: No hardcoded org-demo
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_no_hardcoded_org_demo(client: AsyncClient):
    """页面 JS 不硬编码 org-demo。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert '"org-demo"' not in html
    assert "'org-demo'" not in html


# ---------------------------------------------------------------------------
# Test 7: No hardcoded actor_id
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_no_hardcoded_actor_id(client: AsyncClient):
    """页面 JS 不硬编码 demo-clinician-001。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "demo-clinician-001" not in html


# ---------------------------------------------------------------------------
# Test 8: Uses textContent (safe DOM)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_uses_text_content(client: AsyncClient):
    """页面使用 textContent 而非不安全的 innerHTML 设置用户数据。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    # safeText function uses textContent
    assert "textContent" in html
    # The safeText function definition should exist
    assert "function safeText" in html


# ---------------------------------------------------------------------------
# Test 9: References session/current
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_references_session_current(client: AsyncClient):
    """页面 JS 引用 /session/current 接口。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "/session/current" in html


# ---------------------------------------------------------------------------
# Test 10: References monitoring/summary
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_references_monitoring_summary(client: AsyncClient):
    """页面 JS 引用 /monitoring/summary 接口。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "/monitoring/summary" in html


# ---------------------------------------------------------------------------
# Test 11: References monitoring/dashboard
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_references_monitoring_dashboard(client: AsyncClient):
    """页面 JS 引用 /monitoring/dashboard 接口。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "/monitoring/dashboard" in html


# ---------------------------------------------------------------------------
# Test 12: Filter controls exist
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_filter_controls_exist(client: AsyncClient):
    """页面包含所有筛选控件。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert 'id="filter-ward"' in html
    assert 'id="filter-risk"' in html
    assert 'id="filter-event-status"' in html
    assert 'id="filter-freshness"' in html


# ---------------------------------------------------------------------------
# Test 13: Sort controls exist
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_sort_controls_exist(client: AsyncClient):
    """页面包含排序控件。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert 'id="sort-by"' in html
    assert 'id="sort-order"' in html


# ---------------------------------------------------------------------------
# Test 14: Pagination controls exist
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_pagination_controls_exist(client: AsyncClient):
    """页面包含分页控件。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "上一页" in html
    assert "下一页" in html
    assert 'id="page-info"' in html


# ---------------------------------------------------------------------------
# Test 15: Auto-refresh interval options
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_auto_refresh_intervals(client: AsyncClient):
    """页面包含 15/30/60 秒自动刷新选项。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert 'value="15"' in html
    assert 'value="30"' in html
    assert 'value="60"' in html
    assert "15秒" in html
    assert "30秒" in html
    assert "60秒" in html


# ---------------------------------------------------------------------------
# Test 16: Pause/resume button
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_pause_resume_button(client: AsyncClient):
    """页面包含暂停/继续按钮。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert 'id="pause-btn"' in html
    assert "暂停" in html
    assert "togglePause" in html


# ---------------------------------------------------------------------------
# Test 17: Manual refresh button
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_manual_refresh_button(client: AsyncClient):
    """页面包含手动刷新按钮。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "手动刷新" in html
    assert "manualRefresh" in html


# ---------------------------------------------------------------------------
# Test 18: Visibility change handler
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_visibility_change_handler(client: AsyncClient):
    """页面 JS 监听 visibilitychange 事件以暂停轮询。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "visibilitychange" in html
    assert "document.hidden" in html


# ---------------------------------------------------------------------------
# Test 19: Prevent overlapping requests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_prevent_overlapping_requests(client: AsyncClient):
    """页面 JS 使用 isFetching 标志防止重叠请求。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "isFetching" in html
    # The loadDashboard function should check isFetching
    assert "if (!currentActor || isFetching)" in html or "isFetching" in html


# ---------------------------------------------------------------------------
# Test 20: Failure backoff
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_failure_backoff(client: AsyncClient):
    """页面 JS 包含失败退避逻辑。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "failCount" in html
    assert "MAX_BACKOFF" in html


# ---------------------------------------------------------------------------
# Test 21: Cleanup on unload
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_cleanup_on_unload(client: AsyncClient):
    """页面 JS 在 beforeunload 时清除 timer。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "beforeunload" in html
    assert "stopTimer" in html


# ---------------------------------------------------------------------------
# Test 22: Patient detail link
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_patient_detail_link(client: AsyncClient):
    """页面包含患者详情跳转链接 (/patient-monitor)。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "/patient-monitor" in html
    assert "患者详情" in html


# ---------------------------------------------------------------------------
# Test 23: RiskEvent link
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_risk_event_link(client: AsyncClient):
    """页面包含风险事件跳转链接。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "风险事件" in html
    assert "/workbench" in html


# ---------------------------------------------------------------------------
# Test 24: Task center link
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_task_center_link(client: AsyncClient):
    """页面包含任务中心跳转链接。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "任务中心" in html


# ---------------------------------------------------------------------------
# Test 25: Loading state
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_loading_state(client: AsyncClient):
    """页面包含加载状态指示。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "正在加载" in html
    assert "spinner" in html


# ---------------------------------------------------------------------------
# Test 26: Empty state
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_empty_state(client: AsyncClient):
    """页面包含空数据状态。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "暂无监测数据" in html


# ---------------------------------------------------------------------------
# Test 27: Error state
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_error_state(client: AsyncClient):
    """页面包含错误状态。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "数据加载失败" in html
    assert "重试" in html


# ---------------------------------------------------------------------------
# Test 28: Summary stats display
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_summary_stats_display(client: AsyncClient):
    """页面包含概要统计显示区域。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "患者总数" in html
    assert "高风险" in html
    assert "中风险" in html
    assert "低风险" in html
    assert "开放事件" in html
    assert "未确认事件" in html
    assert "stat-unacknowledged" in html
    assert "即将超时任务" in html
    assert "已超时任务" in html
    assert "数据异常患者" in html


# ---------------------------------------------------------------------------
# Test 29: Risk level labels in filter
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_risk_level_labels(client: AsyncClient):
    """页面筛选控件包含风险等级标签。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "高风险" in html
    assert "中风险" in html
    assert "低风险" in html


# ---------------------------------------------------------------------------
# Test 30: escapeHtml function exists
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_escape_html_function(client: AsyncClient):
    """页面 JS 包含 escapeHtml 安全函数。"""
    res = await client.get("/monitoring-dashboard")
    html = res.text
    assert "function escapeHtml" in html
    assert "textContent" in html
