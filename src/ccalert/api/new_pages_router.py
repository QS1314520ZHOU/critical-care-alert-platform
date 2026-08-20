"""Page routes for all new frontend pages."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter()

_WEB_DIR = Path(__file__).parent.parent / "web"

_PAGE_MAP: dict[str, str] = {
    "/big-screen": "big-screen.html",
    "/nurse-station": "nurse-station.html",
    "/closed-loop-control": "closed-loop-control.html",
    "/data-anomaly": "data-anomaly.html",
    "/user-role-mgmt": "user-role-mgmt.html",
    "/data-source-monitor": "data-source-monitor.html",
    "/device-mgmt": "device-mgmt.html",
    "/patient-risk-summary": "patient-risk-summary.html",
    "/consultation-apply": "consultation-apply.html",
    "/icu-transfer": "icu-transfer.html",
    "/icu-bed-pool": "icu-bed-pool.html",
    "/nursing-record": "nursing-record.html",
    "/ai-decision": "ai-decision.html",
    "/rule-replay": "rule-replay.html",
    "/rule-config": "rule-config.html",
    "/critical-lab-values": "critical-lab-values.html",
    "/emergency-cart": "emergency-cart.html",
    "/contact-scheduling": "contact-scheduling.html",
    "/perioperative": "perioperative.html",
    "/data-export-research": "data-export-research.html",
    "/quality-dashboard": "quality-dashboard.html",
    "/notification-delivery": "notification-delivery.html",
    "/tdm": "tdm.html",
    "/evidence-research": "evidence-research.html",
    "/prehospital": "prehospital.html",
    "/rescue-record": "rescue-record.html",
    "/tele-icu": "tele-icu.html",
    "/prognosis-followup": "prognosis-followup.html",
    "/medical-insurance": "medical-insurance.html",
    "/research-recommend": "research-recommend.html",
    "/hospital-infection": "hospital-infection.html",
    "/digital-twin": "digital-twin.html",
    "/rrt-met": "rrt-met.html",
    "/transfer-assessment": "transfer-assessment.html",
    "/gold-standard": "gold-standard.html",
    "/system-ops": "system-ops.html",
    "/mobile-pda": "mobile-pda.html",
}


def _make_page_handler(filename: str):
    async def handler() -> HTMLResponse:
        html_file = _WEB_DIR / filename
        if html_file.exists():
            return HTMLResponse(
                content=html_file.read_text(encoding="utf-8"),
                headers={"Cache-Control": "no-store"},
            )
        return HTMLResponse(
            content=f"<h1>页面未找到: {filename}</h1>",
            status_code=404,
        )

    return handler


for _route, _file in _PAGE_MAP.items():
    router.add_api_route(
        _route,
        _make_page_handler(_file),
        methods=["GET"],
        response_class=HTMLResponse,
    )
