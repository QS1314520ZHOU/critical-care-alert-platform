"""Tests for the workbench HTML page."""

from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_workbench_accessible(client: AsyncClient):
    """Test 21: /workbench is accessible."""
    res = await client.get("/workbench")
    assert res.status_code == 200
    assert "text/html" in res.headers["content-type"]


@pytest.mark.asyncio
async def test_workbench_contains_warning(client: AsyncClient):
    """Test 22: page contains non-production warning."""
    res = await client.get("/workbench")
    html = res.text
    assert "仅限开发演示" in html or "不可用于临床使用" in html
    assert "非生产" in html or "non-production" in html.lower()


@pytest.mark.asyncio
async def test_workbench_can_load_patients(client: AsyncClient):
    """Test 23: page JavaScript references patient loading."""
    res = await client.get("/workbench")
    html = res.text
    assert "/risk-patients" in html
    assert "loadPatients" in html or "patients" in html.lower()


@pytest.mark.asyncio
async def test_workbench_shows_event_detail(client: AsyncClient):
    """Test 24: page has event detail display area."""
    res = await client.get("/workbench")
    html = res.text
    assert "event-detail" in html
    assert "事件详情" in html


@pytest.mark.asyncio
async def test_workbench_has_lifecycle_buttons(client: AsyncClient):
    """Test 25: page has lifecycle action buttons."""
    res = await client.get("/workbench")
    html = res.text
    assert "确认" in html
    assert "开始评估" in html
    assert "记录干预" in html
    assert "安排复查" in html
    assert "解除" in html


@pytest.mark.asyncio
async def test_workbench_uses_expected_version(client: AsyncClient):
    """Test 26: page JS uses expected_version."""
    res = await client.get("/workbench")
    html = res.text
    assert "expected_version" in html


@pytest.mark.asyncio
async def test_workbench_no_real_patient_data(client: AsyncClient):
    """Test 27: page does not contain real patient data."""
    res = await client.get("/workbench")
    html = res.text
    # No hardcoded real names, IDs, or hospital names
    real_patterns = ["张三", "李四", "王五", "110101", "13800138000"]
    for pattern in real_patterns:
        assert pattern not in html, f"Page should not contain: {pattern}"
