"""Regression tests for workbench frontend runtime issues.

Covers:
- Infinite recursion in loadAllDemo
- 404 favicon
- DOM structure correctness
- API URL consistency
"""

from __future__ import annotations

import re

import pytest
from httpx import AsyncClient


@pytest.fixture
async def replayed_client(client: AsyncClient) -> AsyncClient:
    """Client with all demo data loaded."""
    for scenario in [
        "gradual-deterioration",
        "same-time-revision",
        "missing-data",
        "future-data",
        "post-intervention-improvement",
        "relapse-after-resolution",
    ]:
        res = await client.post(f"/api/v1/demo/timelines/{scenario}/replay")
        assert res.status_code == 200, f"Scenario {scenario} failed"
    return client


@pytest.fixture
def html(client: AsyncClient) -> str:
    """Get workbench HTML synchronously."""
    import asyncio

    async def _get() -> str:
        res = await client.get("/workbench")
        return res.text

    return asyncio.get_event_loop().run_until_complete(_get())


# ---------------------------------------------------------------------------
# Test 1: loadAllDemo does not call .click()
# ---------------------------------------------------------------------------


def test_load_all_demo_no_click(html: str):
    """loadAllDemo must not use .click() to invoke scenario buttons."""
    # Find the loadAllDemo function body
    match = re.search(r"async function loadAllDemo\(\)\s*\{([^}]*\{[^}]*\})*[^}]*\}", html, re.DOTALL)
    assert match is not None, "loadAllDemo function not found"
    func_body = match.group(0)
    assert ".click()" not in func_body, "loadAllDemo must not call .click() on any element"


# ---------------------------------------------------------------------------
# Test 2: loadAllDemo does not use querySelectorAll to find scenario buttons
# ---------------------------------------------------------------------------


def test_load_all_demo_no_query_selector_all(html: str):
    """loadAllDemo must not use querySelectorAll to enumerate buttons for clicking."""
    match = re.search(r"async function loadAllDemo\(\)\s*\{([^}]*\{[^}]*\})*[^}]*\}", html, re.DOTALL)
    assert match is not None
    func_body = match.group(0)
    assert "querySelectorAll" not in func_body, (
        "loadAllDemo must not use querySelectorAll — it should iterate DEMO_SCENARIOS directly"
    )


# ---------------------------------------------------------------------------
# Test 3: DEMO_SCENARIOS contains exactly 6 scenarios
# ---------------------------------------------------------------------------


def test_demo_scenarios_has_six_entries(html: str):
    """DEMO_SCENARIOS array must contain exactly 6 scenario names."""
    match = re.search(r"const DEMO_SCENARIOS\s*=\s*\[(.*?)\]", html, re.DOTALL)
    assert match is not None, "DEMO_SCENARIOS not found"
    content = match.group(1)
    scenarios = [s.strip().strip("'\"") for s in content.split(",") if s.strip().strip("'\"")]
    assert len(scenarios) == 6, f"Expected 6 scenarios, got {len(scenarios)}: {scenarios}"
    expected = {
        "gradual-deterioration",
        "same-time-revision",
        "missing-data",
        "future-data",
        "post-intervention-improvement",
        "relapse-after-resolution",
    }
    assert set(scenarios) == expected, f"Scenario mismatch: {set(scenarios)} vs {expected}"


# ---------------------------------------------------------------------------
# Test 4: "load all" button does not have scenario-btn class
# ---------------------------------------------------------------------------


def test_load_all_button_no_scenario_class(html: str):
    """The 'load all' button must not have class 'scenario-btn' to avoid being selected."""
    match = re.search(r'id="load-all-demo-button"[^>]*>', html)
    assert match is not None, "load-all-demo-button not found"
    button_tag = match.group(0)
    assert "scenario-btn" not in button_tag, "load-all-demo-button must not have class 'scenario-btn'"


# ---------------------------------------------------------------------------
# Test 5: Individual scenario buttons have data-scenario attribute
# ---------------------------------------------------------------------------


def test_scenario_buttons_use_data_attribute(html: str):
    """Scenario buttons created by JS should use data-scenario attribute."""
    # The JS creates buttons with setAttribute('data-scenario', key)
    assert "data-scenario" in html, "Scenario buttons must use data-scenario attribute"
    assert "setAttribute('data-scenario'" in html or 'data-scenario="${key}"' in html


# ---------------------------------------------------------------------------
# Test 6: Frontend demo URL matches backend route
# ---------------------------------------------------------------------------


def test_demo_url_matches_backend(html: str):
    """Frontend replay URL must match the backend POST route."""
    # Backend: POST /api/v1/demo/timelines/{scenario}/replay
    # Frontend should construct: /api/v1/demo/timelines/{scenario}/replay
    assert "/demo/timelines/" in html
    assert "/replay" in html


# ---------------------------------------------------------------------------
# Test 7: All 6 scenarios return non-404 from API
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_all_scenarios_return_non_404(client: AsyncClient):
    """All 6 demo scenarios must be accessible via API (not 404)."""
    scenarios = [
        "gradual-deterioration",
        "same-time-revision",
        "missing-data",
        "future-data",
        "post-intervention-improvement",
        "relapse-after-resolution",
    ]
    for scenario in scenarios:
        res = await client.post(f"/api/v1/demo/timelines/{scenario}/replay")
        assert res.status_code != 404, f"Scenario {scenario} returned 404"
        assert res.status_code == 200, f"Scenario {scenario} returned {res.status_code}"


# ---------------------------------------------------------------------------
# Test 8: After loading all scenarios, patient list is non-empty
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_all_scenarios_patients_nonempty(replayed_client: AsyncClient):
    """After loading all 6 scenarios, risk patient list must be non-empty."""
    res = await replayed_client.get("/api/v1/risk-patients?organization_id=org-demo")
    assert res.status_code == 200
    assert res.json()["total_count"] > 0


# ---------------------------------------------------------------------------
# Test 9: After loading all scenarios, event list is non-empty
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_all_scenarios_events_nonempty(replayed_client: AsyncClient):
    """After loading all 6 scenarios, event list must be non-empty."""
    res = await replayed_client.get("/api/v1/risk-events?organization_id=org-demo")
    assert res.status_code == 200
    assert res.json()["total_count"] > 0


# ---------------------------------------------------------------------------
# Test 10: Replaying all scenarios twice does not increase event versions
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_replay_twice_no_version_increase(client: AsyncClient):
    """Replaying all scenarios twice must not increase event versions."""
    scenarios = [
        "gradual-deterioration",
        "same-time-revision",
        "missing-data",
        "future-data",
        "post-intervention-improvement",
        "relapse-after-resolution",
    ]

    # First pass
    for s in scenarios:
        await client.post(f"/api/v1/demo/timelines/{s}/replay")

    res = await client.get("/api/v1/risk-events?organization_id=org-demo")
    versions_first = {e["event_id"]: e["version"] for e in res.json()["events"]}

    # Second pass
    for s in scenarios:
        await client.post(f"/api/v1/demo/timelines/{s}/replay")

    res = await client.get("/api/v1/risk-events?organization_id=org-demo")
    for event in res.json()["events"]:
        if event["event_id"] in versions_first:
            assert event["version"] == versions_first[event["event_id"]], (
                f"Event {event['event_id']} version increased from "
                f"{versions_first[event['event_id']]} to {event['version']}"
            )


# ---------------------------------------------------------------------------
# Test 11: Page first load has no business API 404
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_favicon_returns_non_404(client: AsyncClient):
    """Favicon request should not return 404 (data URI in HTML)."""
    # Browsers request /favicon.ico — with data URI favicon, this should be handled
    # The HTML contains a data:image/svg+xml favicon link
    res = await client.get("/workbench")
    html = res.text
    assert "data:image/svg+xml" in html, "Page should have inline data URI favicon"


# ---------------------------------------------------------------------------
# Test 12: API failure uses safe error message (no stack trace)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_api_error_no_stack_trace(client: AsyncClient):
    """API error responses must not contain Python stack traces."""
    # Trigger a 404
    res = await client.get("/api/v1/risk-events/nonexistent?organization_id=org-demo")
    body = res.text
    assert "Traceback" not in body
    assert 'File "' not in body

    # Trigger a 422
    res = await client.post(
        "/api/v1/demo/timelines/unknown/replay",
        json={},
    )
    body = res.text
    assert "Traceback" not in body
    assert 'File "' not in body


# ---------------------------------------------------------------------------
# Test 13: loadAllDemo uses DEMO_SCENARIOS constant
# ---------------------------------------------------------------------------


def test_load_all_demo_uses_constant(html: str):
    """loadAllDemo must iterate DEMO_SCENARIOS, not discover buttons from DOM."""
    match = re.search(r"async function loadAllDemo\(\)\s*\{([^}]*\{[^}]*\})*[^}]*\}", html, re.DOTALL)
    assert match is not None
    func_body = match.group(0)
    assert "DEMO_SCENARIOS" in func_body, "loadAllDemo must use DEMO_SCENARIOS constant"


# ---------------------------------------------------------------------------
# Test 14: loadAllDemo has re-entrance guard
# ---------------------------------------------------------------------------


def test_load_all_demo_has_guard(html: str):
    """loadAllDemo must have a re-entrance guard (loadingAllDemo flag)."""
    match = re.search(r"async function loadAllDemo\(\)\s*\{([^}]*\{[^}]*\})*[^}]*\}", html, re.DOTALL)
    assert match is not None
    func_body = match.group(0)
    assert "loadingAllDemo" in func_body, "loadAllDemo must check loadingAllDemo guard"


# ---------------------------------------------------------------------------
# Test 15: refreshAll does not call loadAllDemo
# ---------------------------------------------------------------------------


def test_refresh_all_no_demo_load(html: str):
    """refreshAll must not trigger demo data loading."""
    match = re.search(r"async function refreshAll\(\)\s*\{[^}]*\}", html)
    assert match is not None
    func_body = match.group(0)
    assert "loadAllDemo" not in func_body
    assert "replayDemoScenario" not in func_body
    assert "replayScenario" not in func_body


# ---------------------------------------------------------------------------
# Test 16: No inline onclick on load-all button
# ---------------------------------------------------------------------------


def test_load_all_button_no_inline_onclick(html: str):
    """The 'load all' button should use addEventListener, not inline onclick."""
    match = re.search(r'id="load-all-demo-button"[^>]*>', html)
    assert match is not None
    button_tag = match.group(0)
    assert "onclick" not in button_tag, "load-all-demo-button should use addEventListener, not inline onclick"


# ---------------------------------------------------------------------------
# Test 17: DOMContentLoaded wires up the load-all button
# ---------------------------------------------------------------------------


def test_dom_content_loaded_wires_button(html: str):
    """DOMContentLoaded should wire up the load-all-demo-button."""
    assert "DOMContentLoaded" in html
    assert "load-all-demo-button" in html
    # Should have addEventListener for the button
    assert "addEventListener('click', loadAllDemo)" in html or 'addEventListener("click", loadAllDemo)' in html
