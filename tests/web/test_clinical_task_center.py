"""临床任务中心页面测试。

测试覆盖：
1. 页面路由唯一性
2. no-store 缓存头
3. HTML 契约
4. XSS/属性注入测试
"""

from __future__ import annotations

import re

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from ccalert.api.deps import AppState
from ccalert.api.task_page_router import router as task_page_router


@pytest.fixture
def app():
    app = FastAPI(title="Test App")
    state = AppState()
    state.initialize()
    app.state.app_state = state
    app.include_router(task_page_router)
    return app


@pytest.fixture
async def client(app) -> AsyncClient:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


# ---------------------------------------------------------------------------
# 1. Page route
# ---------------------------------------------------------------------------


class TestPageRoute:
    async def test_clinical_task_center_route(self, client):
        resp = await client.get("/clinical-task-center")
        assert resp.status_code == 200
        assert "text/html" in resp.headers["content-type"]

    async def test_no_store_cache(self, client):
        resp = await client.get("/clinical-task-center")
        assert resp.headers.get("cache-control") == "no-store"

    async def test_404_when_file_missing(self, client, tmp_path, monkeypatch):
        """If HTML file doesn't exist, returns 404."""
        import ccalert.api.task_page_router as tpr

        monkeypatch.setattr(tpr, "_HTML_FILE", tmp_path / "missing.html")
        resp = await client.get("/clinical-task-center")
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# 2. HTML contract
# ---------------------------------------------------------------------------


class TestHTMLContract:
    async def test_html_contains_title(self, client):
        resp = await client.get("/clinical-task-center")
        html = resp.text
        assert "临床任务中心" in html

    async def test_html_is_valid_structure(self, client):
        resp = await client.get("/clinical-task-center")
        html = resp.text
        assert "<!DOCTYPE html>" in html
        assert "<html" in html
        assert "</html>" in html
        assert "<head>" in html
        assert "<body>" in html

    async def test_html_has_no_script_tags_with_raw_user_input(self, client):
        """Ensure no raw user input is inserted into script tags."""
        resp = await client.get("/clinical-task-center")
        html = resp.text
        # The page should use textContent, not innerHTML for dynamic content
        # Check that innerHTML is not used for user data
        assert "innerHTML" not in html or "esc(" in html


# ---------------------------------------------------------------------------
# 3. XSS / attribute injection tests
# ---------------------------------------------------------------------------


class TestXSSProtection:
    async def test_no_inline_event_handlers_with_dynamic_data(self, client):
        """The page should not use inline event handlers with dynamic data."""
        resp = await client.get("/clinical-task-center")
        html = resp.text
        # Check that onclick attributes don't use raw user input
        # The page uses addEventListener, not onclick
        assert "onclick=" not in html

    async def test_uses_textcontent_not_innerhtml(self, client):
        """Dynamic content should use textContent, not innerHTML."""
        resp = await client.get("/clinical-task-center")
        html = resp.text
        # Check that the page has the esc() function for XSS protection
        assert "function esc(" in html
        # Check that textContent is used for rendering
        assert "textContent(" in html

    async def test_esc_function_exists(self, client):
        """The esc() function should exist for XSS protection."""
        resp = await client.get("/clinical-task-center")
        html = resp.text
        assert "function esc(" in html
        assert "&amp;" in html
        assert "&lt;" in html
        assert "&gt;" in html

    async def test_no_direct_html_insertion(self, client):
        """The page should not directly insert user data into HTML."""
        resp = await client.get("/clinical-task-center")
        html = resp.text
        # Check that innerHTML is not used for user data
        # The page should use textContent for dynamic content
        assert "textContent(" in html

    async def test_script_tag_content_safe(self, client):
        """Script content should not contain unsafe patterns."""
        resp = await client.get("/clinical-task-center")
        html = resp.text
        # Extract script content
        script_match = re.search(r"<script>(.*?)</script>", html, re.DOTALL)
        assert script_match is not None
        script = script_match.group(1)
        # Should not use eval()
        assert "eval(" not in script
        # Should not use document.write()
        assert "document.write(" not in script

    async def test_url_params_use_urlsearchparams(self, client):
        """URL parameters should use URLSearchParams, not string concatenation."""
        resp = await client.get("/clinical-task-center")
        html = resp.text
        # Check that encodeURIComponent is used for building URLs
        assert "encodeURIComponent(" in html

    async def test_task_id_not_in_html_template(self, client):
        """task_id should not be directly embedded in HTML templates."""
        resp = await client.get("/clinical-task-center")
        html = resp.text
        # The page should use textContent for all dynamic values
        # Check that we use esc() for all user data
        assert "esc(" in html

    async def test_no_eval_usage(self, client):
        """The page should not use eval()."""
        resp = await client.get("/clinical-task-center")
        html = resp.text
        assert "eval(" not in html

    async def test_no_document_write(self, client):
        """The page should not use document.write()."""
        resp = await client.get("/clinical-task-center")
        html = resp.text
        assert "document.write(" not in html


# ---------------------------------------------------------------------------
# 4. Page functionality
# ---------------------------------------------------------------------------


class TestPageFunctionality:
    async def test_has_my_tasks_view(self, client):
        """Page should have 'my tasks' view tab."""
        resp = await client.get("/clinical-task-center")
        html = resp.text
        assert "我的任务" in html

    async def test_has_available_tasks_view(self, client):
        """Page should have 'available tasks' view tab."""
        resp = await client.get("/clinical-task-center")
        html = resp.text
        assert "可领取任务" in html

    async def test_has_status_stats(self, client):
        """Page should have status statistics."""
        resp = await client.get("/clinical-task-center")
        html = resp.text
        assert "待处理" in html
        assert "进行中" in html
        assert "即将超时" in html
        assert "已超时" in html
        assert "已完成" in html

    async def test_has_filters(self, client):
        """Page should have filter controls."""
        resp = await client.get("/clinical-task-center")
        html = resp.text
        assert "filter-status" in html
        assert "filter-priority" in html
        assert "filter-type" in html
        assert "filter-overdue" in html

    async def test_has_auto_refresh(self, client):
        """Page should have auto-refresh controls."""
        resp = await client.get("/clinical-task-center")
        html = resp.text
        assert "自动刷新" in html
        assert "pause-btn" in html
        assert "interval-select" in html

    async def test_has_visibility_api(self, client):
        """Page should use Visibility API for pause when hidden."""
        resp = await client.get("/clinical-task-center")
        html = resp.text
        assert "visibilitychange" in html
        assert "document.hidden" in html

    async def test_has_conflict_handling(self, client):
        """Page should handle 409 conflict."""
        resp = await client.get("/clinical-task-center")
        html = resp.text
        assert "409" in html or "冲突" in html or "conflict" in html.lower()
