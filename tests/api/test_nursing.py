"""护理评估与记录 API 测试。"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from ccalert.api.app import create_app
from ccalert.api.deps import DEMO_ACTOR_ID, DEMO_FACILITY_ID, DEMO_ORG_ID

pytestmark = pytest.mark.api


@pytest.fixture()
def client() -> TestClient:
    app = create_app()
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture()
def demo_headers() -> dict[str, str]:
    return {
        "X-Demo-Actor-Id": DEMO_ACTOR_ID,
        "X-Demo-Organization-Id": DEMO_ORG_ID,
        "X-Demo-Facility-Id": DEMO_FACILITY_ID,
        "X-Demo-Roles": "nurse",
    }


class TestCreateAssessment:
    """创建护理评估测试。"""

    def test_create_returns_201(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        payload = {
            "patient_id": "patient-001",
            "encounter_id": "enc-001",
            "assessment_type": "braden",
            "patient_name": "王建国",
            "bed_code": "ICU-05-03",
            "score": 12,
            "risk_level": "high",
            "details": {"sensory": 2, "moisture": 2, "activity": 2, "mobility": 2, "nutrition": 2, "friction": 2},
        }
        resp = client.post("/api/v1/nursing/assessments", json=payload, headers=demo_headers)
        assert resp.status_code == 201
        data = resp.json()
        assert data["assessment_type"] == "braden"
        assert data["score"] == 12
        assert data["risk_level"] == "high"
        assert data["status"] == "completed"

    def test_create_admission_assessment(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        payload = {
            "patient_id": "patient-001",
            "assessment_type": "admission",
            "score": 82,
            "risk_level": "medium",
        }
        resp = client.post("/api/v1/nursing/assessments", json=payload, headers=demo_headers)
        assert resp.status_code == 201
        assert resp.json()["assessment_type"] == "admission"

    def test_create_missing_required_returns_422(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        payload = {"patient_id": "p1"}
        resp = client.post("/api/v1/nursing/assessments", json=payload, headers=demo_headers)
        assert resp.status_code == 422


class TestListAssessments:
    """查询评估列表测试。"""

    def test_list_returns_assessments(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        # Create two assessments
        client.post(
            "/api/v1/nursing/assessments",
            json={"patient_id": "p1", "assessment_type": "braden", "score": 12},
            headers=demo_headers,
        )
        client.post(
            "/api/v1/nursing/assessments",
            json={"patient_id": "p1", "assessment_type": "admission", "score": 82},
            headers=demo_headers,
        )
        resp = client.get("/api/v1/nursing/assessments?patient_id=p1", headers=demo_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["items"]) == 2

    def test_list_filter_by_type(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        client.post(
            "/api/v1/nursing/assessments",
            json={"patient_id": "p2", "assessment_type": "braden", "score": 12},
            headers=demo_headers,
        )
        client.post(
            "/api/v1/nursing/assessments",
            json={"patient_id": "p2", "assessment_type": "admission", "score": 82},
            headers=demo_headers,
        )
        resp = client.get("/api/v1/nursing/assessments?patient_id=p2&assessment_type=braden", headers=demo_headers)
        assert resp.status_code == 200
        assert len(resp.json()["items"]) == 1
        assert resp.json()["items"][0]["assessment_type"] == "braden"


class TestVitalSigns:
    """生命体征测试。"""

    def test_record_vital_signs(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        payload = {
            "patient_id": "p1",
            "encounter_id": "enc-001",
            "observed_at": "2025-06-15T14:00:00",
            "heart_rate": 128,
            "systolic_bp": 86,
            "diastolic_bp": 54,
            "spo2": 88,
            "respiratory_rate": 28,
            "temperature": 38.6,
            "recorded_by_name": "张护士",
        }
        resp = client.post("/api/v1/nursing/vital-signs", json=payload, headers=demo_headers)
        assert resp.status_code == 201
        data = resp.json()
        assert data["heart_rate"] == 128
        assert data["spo2"] == 88
        assert data["temperature"] == 38.6
        assert data["observation_type"] == "vital_sign"

    def test_list_vital_signs(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        # Record two sets of vitals
        for hr in [128, 122]:
            client.post(
                "/api/v1/nursing/vital-signs",
                json={
                    "patient_id": "p3",
                    "observed_at": "2025-06-15T14:00:00",
                    "heart_rate": hr,
                },
                headers=demo_headers,
            )
        resp = client.get("/api/v1/nursing/vital-signs?patient_id=p3", headers=demo_headers)
        assert resp.status_code == 200
        assert len(resp.json()["items"]) == 2


class TestIntakeOutput:
    """出入量测试。"""

    def test_record_intake_output(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        payload = {
            "patient_id": "p1",
            "encounter_id": "enc-001",
            "observed_at": "2025-06-15T14:00:00",
            "intake_total_ml": 4050,
            "output_total_ml": 4450,
            "intake_details": {"静脉输液": 1850, "肠内营养": 600, "口服": 400, "药物": 1200},
            "output_details": {"尿量": 680, "引流": 420, "CRRT超滤": 3200, "其他": 150},
        }
        resp = client.post("/api/v1/nursing/intake-output", json=payload, headers=demo_headers)
        assert resp.status_code == 201
        data = resp.json()
        assert data["intake_total_ml"] == 4050
        assert data["output_total_ml"] == 4450
        assert data["observation_type"] == "intake_output"


class TestGCS:
    """GCS 评分测试。"""

    def test_record_gcs(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        payload = {
            "patient_id": "p1",
            "encounter_id": "enc-001",
            "observed_at": "2025-06-15T14:00:00",
            "gcs_eye": 3,
            "gcs_verbal": 3,
            "gcs_motor": 4,
        }
        resp = client.post("/api/v1/nursing/gcs", json=payload, headers=demo_headers)
        assert resp.status_code == 201
        data = resp.json()
        assert data["gcs_eye"] == 3
        assert data["gcs_verbal"] == 3
        assert data["gcs_motor"] == 4
        assert data["gcs_total"] == 10

    def test_gcs_invalid_range_returns_422(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        payload = {
            "patient_id": "p1",
            "observed_at": "2025-06-15T14:00:00",
            "gcs_eye": 5,  # Invalid: max is 4
            "gcs_verbal": 3,
            "gcs_motor": 4,
        }
        resp = client.post("/api/v1/nursing/gcs", json=payload, headers=demo_headers)
        assert resp.status_code == 422


class TestNursingMeasures:
    """护理措施测试。"""

    def test_record_measure(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        payload = {
            "patient_id": "p1",
            "encounter_id": "enc-001",
            "category": "position_skin",
            "items": ["半卧位30°", "减压敷料已更换", "皮肤完整性评估: Braden 12分"],
        }
        resp = client.post("/api/v1/nursing/measures", json=payload, headers=demo_headers)
        assert resp.status_code == 201
        data = resp.json()
        assert data["category"] == "position_skin"
        assert len(data["items"]) == 3

    def test_list_measures(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        # Record two measures
        for cat in ["oral_care", "airway"]:
            client.post(
                "/api/v1/nursing/measures",
                json={"patient_id": "p1", "encounter_id": "enc-002", "category": cat, "items": ["措施A"]},
                headers=demo_headers,
            )
        resp = client.get("/api/v1/nursing/measures?encounter_id=enc-002", headers=demo_headers)
        assert resp.status_code == 200
        assert len(resp.json()["items"]) == 2

    def test_measure_empty_items_returns_422(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        payload = {
            "patient_id": "p1",
            "category": "safety",
            "items": [],
        }
        resp = client.post("/api/v1/nursing/measures", json=payload, headers=demo_headers)
        assert resp.status_code == 422
