"""编码映射与单位转换 API 测试。"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from ccalert.api.app import create_app


@pytest.fixture()
def client() -> TestClient:
    app = create_app()
    return TestClient(app)


_HEADERS = {"X-Demo-Auth": "true"}


# ---------------------------------------------------------------------------
# MappingRule CRUD
# ---------------------------------------------------------------------------


class TestMappingRuleCRUD:
    def test_create_mapping_rule(self, client: TestClient) -> None:
        resp = client.post(
            "/api/v1/mapping-rules",
            json={
                "source_system": "HIS",
                "source_code": "HR",
                "target_code": "HEART_RATE",
                "source_display": "心率",
                "target_display": "Heart Rate",
            },
            headers=_HEADERS,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["source_code"] == "HR"
        assert data["target_code"] == "HEART_RATE"
        assert data["mapping_type"] == "direct"
        assert data["active"] is True

    def test_create_invalid_type(self, client: TestClient) -> None:
        resp = client.post(
            "/api/v1/mapping-rules",
            json={"source_system": "HIS", "source_code": "X", "target_code": "Y", "mapping_type": "bad"},
            headers=_HEADERS,
        )
        assert resp.status_code == 422

    def test_list_mapping_rules(self, client: TestClient) -> None:
        client.post(
            "/api/v1/mapping-rules",
            json={"source_system": "HIS", "source_code": "HR", "target_code": "HEART_RATE"},
            headers=_HEADERS,
        )
        client.post(
            "/api/v1/mapping-rules",
            json={"source_system": "HIS", "source_code": "RR", "target_code": "RESPIRATORY_RATE"},
            headers=_HEADERS,
        )
        resp = client.get("/api/v1/mapping-rules", headers=_HEADERS)
        assert resp.status_code == 200
        assert resp.json()["total_count"] == 2

    def test_list_with_source_filter(self, client: TestClient) -> None:
        client.post(
            "/api/v1/mapping-rules",
            json={"source_system": "HIS", "source_code": "HR", "target_code": "HEART_RATE"},
            headers=_HEADERS,
        )
        client.post(
            "/api/v1/mapping-rules",
            json={"source_system": "LIS", "source_code": "WBC", "target_code": "WBC"},
            headers=_HEADERS,
        )
        resp = client.get("/api/v1/mapping-rules?source_system=HIS", headers=_HEADERS)
        assert resp.status_code == 200
        assert resp.json()["total_count"] == 1

    def test_delete_mapping_rule(self, client: TestClient) -> None:
        create_resp = client.post(
            "/api/v1/mapping-rules",
            json={"source_system": "HIS", "source_code": "HR", "target_code": "HEART_RATE"},
            headers=_HEADERS,
        )
        rule_id = create_resp.json()["rule_id"]
        resp = client.delete(f"/api/v1/mapping-rules/{rule_id}", headers=_HEADERS)
        assert resp.status_code == 200

    def test_delete_nonexistent(self, client: TestClient) -> None:
        resp = client.delete("/api/v1/mapping-rules/nonexistent", headers=_HEADERS)
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Translate
# ---------------------------------------------------------------------------


class TestTranslate:
    def test_translate_found(self, client: TestClient) -> None:
        client.post(
            "/api/v1/mapping-rules",
            json={"source_system": "HIS", "source_code": "HR", "target_code": "HEART_RATE"},
            headers=_HEADERS,
        )
        resp = client.post(
            "/api/v1/mapping-rules/translate",
            json={"source_system": "HIS", "codes": ["HR"]},
            headers=_HEADERS,
        )
        assert resp.status_code == 200
        results = resp.json()["results"]
        assert len(results) == 1
        assert results[0]["mapped"] is True
        assert results[0]["target_code"] == "HEART_RATE"

    def test_translate_not_found(self, client: TestClient) -> None:
        resp = client.post(
            "/api/v1/mapping-rules/translate",
            json={"source_system": "HIS", "codes": ["UNKNOWN"]},
            headers=_HEADERS,
        )
        assert resp.status_code == 200
        results = resp.json()["results"]
        assert results[0]["mapped"] is False

    def test_translate_batch(self, client: TestClient) -> None:
        client.post(
            "/api/v1/mapping-rules",
            json={"source_system": "HIS", "source_code": "HR", "target_code": "HEART_RATE"},
            headers=_HEADERS,
        )
        client.post(
            "/api/v1/mapping-rules",
            json={"source_system": "HIS", "source_code": "RR", "target_code": "RESPIRATORY_RATE"},
            headers=_HEADERS,
        )
        resp = client.post(
            "/api/v1/mapping-rules/translate",
            json={"source_system": "HIS", "codes": ["HR", "RR", "UNKNOWN"]},
            headers=_HEADERS,
        )
        assert resp.status_code == 200
        results = resp.json()["results"]
        assert len(results) == 3
        assert results[0]["mapped"] is True
        assert results[1]["mapped"] is True
        assert results[2]["mapped"] is False


# ---------------------------------------------------------------------------
# UnitConversionRule CRUD
# ---------------------------------------------------------------------------


class TestUnitConversionCRUD:
    def test_create_unit_conversion(self, client: TestClient) -> None:
        resp = client.post(
            "/api/v1/unit-conversions",
            json={"from_unit": "kPa", "to_unit": "mmHg", "factor": 7.50062},
            headers=_HEADERS,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["from_unit"] == "kPa"
        assert data["to_unit"] == "mmHg"
        assert data["factor"] == 7.50062

    def test_list_unit_conversions(self, client: TestClient) -> None:
        client.post(
            "/api/v1/unit-conversions",
            json={"from_unit": "kPa", "to_unit": "mmHg", "factor": 7.50062},
            headers=_HEADERS,
        )
        resp = client.get("/api/v1/unit-conversions", headers=_HEADERS)
        assert resp.status_code == 200
        assert resp.json()["total_count"] >= 1

    def test_delete_unit_conversion(self, client: TestClient) -> None:
        create_resp = client.post(
            "/api/v1/unit-conversions",
            json={"from_unit": "kPa", "to_unit": "mmHg", "factor": 7.50062},
            headers=_HEADERS,
        )
        rule_id = create_resp.json()["rule_id"]
        resp = client.delete(f"/api/v1/unit-conversions/{rule_id}", headers=_HEADERS)
        assert resp.status_code == 200


# ---------------------------------------------------------------------------
# Convert Unit
# ---------------------------------------------------------------------------


class TestConvertUnit:
    def test_convert_with_existing_rule(self, client: TestClient) -> None:
        client.post(
            "/api/v1/unit-conversions",
            json={"from_unit": "kPa", "to_unit": "mmHg", "factor": 7.50062, "precision": 2},
            headers=_HEADERS,
        )
        resp = client.post(
            "/api/v1/unit-conversions/convert",
            json={"value": 10.0, "from_unit": "kPa", "to_unit": "mmHg"},
            headers=_HEADERS,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert abs(data["converted_value"] - 75.01) < 0.1

    def test_convert_same_unit(self, client: TestClient) -> None:
        resp = client.post(
            "/api/v1/unit-conversions/convert",
            json={"value": 42.5, "from_unit": "mmHg", "to_unit": "mmHg"},
            headers=_HEADERS,
        )
        assert resp.status_code == 200
        assert resp.json()["converted_value"] == 42.5

    def test_convert_no_rule(self, client: TestClient) -> None:
        resp = client.post(
            "/api/v1/unit-conversions/convert",
            json={"value": 10.0, "from_unit": "xyz", "to_unit": "abc"},
            headers=_HEADERS,
        )
        assert resp.status_code == 422
