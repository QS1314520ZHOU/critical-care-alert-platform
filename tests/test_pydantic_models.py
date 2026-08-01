"""Pydantic 模型独立验证测试。

覆盖: ScoreResult, ScoreComponent, ScoreWindowSpec, FacilityUnitProfile,
      UnitConversionRule, ResolvedIdentity
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from ccalert.domain.scoring.score_result import ScoreComponent, ScoreResult
from ccalert.domain.scoring.window_spec import ScoreWindowSpec, WindowSpec
from ccalert.domain.units.models import ConversionRule, FacilityUnitProfile
from ccalert.ports.identity_resolver import ResolvedIdentity

UTC_NOW = datetime.now(UTC)


# --- ScoreResult ---
class TestScoreResult:
    def test_normal_construction(self):
        r = ScoreResult(
            score_name="NEWS2",
            rulepack_version="1.0",
            window_spec_id="w1",
            evaluation_time=UTC_NOW,
            total_score=5,
            result_status="complete",
            completeness=1.0,
            components=[],
            schema_version="1.0",
        )
        assert r.score_name == "NEWS2"

    def test_frozen(self):
        r = ScoreResult(
            score_name="S",
            rulepack_version="V",
            window_spec_id="W",
            evaluation_time=UTC_NOW,
            result_status="complete",
            completeness=1.0,
            components=[],
        )
        with pytest.raises(ValidationError):
            r.score_name = "X"  # type: ignore[misc]

    def test_extra_field_rejected(self):
        with pytest.raises(ValidationError):
            ScoreResult(
                score_name="S",
                rulepack_version="V",
                window_spec_id="W",
                evaluation_time=UTC_NOW,
                result_status="complete",
                completeness=1.0,
                components=[],
                bad="nope",
            )  # type: ignore[arg-type]

    def test_naive_datetime_rejected(self):
        with pytest.raises(ValidationError, match="timezone-aware"):
            ScoreResult(
                score_name="S",
                rulepack_version="V",
                window_spec_id="W",
                evaluation_time=datetime(2025, 1, 1),
                result_status="complete",
                completeness=1.0,
                components=[],
            )

    def test_completeness_range(self):
        with pytest.raises(ValidationError):
            ScoreResult(
                score_name="S",
                rulepack_version="V",
                window_spec_id="W",
                evaluation_time=UTC_NOW,
                result_status="complete",
                completeness=1.5,
                components=[],
            )

    def test_invalid_result_status(self):
        with pytest.raises(ValidationError):
            ScoreResult(
                score_name="S",
                rulepack_version="V",
                window_spec_id="W",
                evaluation_time=UTC_NOW,
                result_status="invalid",
                completeness=1.0,
                components=[],
            )

    def test_json_roundtrip(self):
        r = ScoreResult(
            score_name="NEWS2",
            score_variant="news2_2017",
            rulepack_id="news2-1.0",
            rulepack_version="1.0",
            window_spec_id="w1",
            evaluation_time=UTC_NOW,
            total_score=5,
            result_status="complete",
            completeness=1.0,
            components=[],
            schema_version="1.0",
        )
        data = r.model_dump_json()
        restored = ScoreResult.model_validate_json(data)
        assert restored.score_name == r.score_name
        assert restored.total_score == r.total_score

    def test_schema_version_present(self):
        r = ScoreResult(
            score_name="S",
            rulepack_version="V",
            window_spec_id="W",
            evaluation_time=UTC_NOW,
            result_status="complete",
            completeness=1.0,
            components=[],
        )
        assert r.schema_version == "1.0"


# --- ScoreComponent ---
class TestScoreComponent:
    def test_normal_construction(self):
        c = ScoreComponent(name="hr", raw_value=82.0, unit_source="reported")
        assert c.name == "hr"

    def test_frozen(self):
        c = ScoreComponent(name="hr")
        with pytest.raises(ValidationError):
            c.name = "x"  # type: ignore[misc]

    def test_extra_rejected(self):
        with pytest.raises(ValidationError):
            ScoreComponent(name="hr", bad="nope")  # type: ignore[arg-type]

    def test_json_roundtrip(self):
        c = ScoreComponent(name="hr", raw_value=82.0, observed_at=UTC_NOW)
        data = c.model_dump_json()
        restored = ScoreComponent.model_validate_json(data)
        assert restored.name == c.name


# --- ScoreWindowSpec ---
class TestScoreWindowSpec:
    def test_normal_construction(self):
        w = ScoreWindowSpec(
            spec_id="w1",
            score_name="NEWS2",
            rulepack_version="1.0",
            components=[
                WindowSpec(
                    component_name="hr",
                    lookback_window=timedelta(hours=4),
                    max_staleness=timedelta(hours=1),
                    aggregation="latest",
                )
            ],
        )
        assert w.score_name == "NEWS2"

    def test_frozen(self):
        w = ScoreWindowSpec(spec_id="w1", score_name="S", rulepack_version="V", components=[])
        with pytest.raises(ValidationError):
            w.score_name = "X"  # type: ignore[misc]

    def test_empty_id_rejected(self):
        with pytest.raises(ValidationError, match="不能为空"):
            ScoreWindowSpec(spec_id="", score_name="S", rulepack_version="V", components=[])

    def test_json_roundtrip(self):
        w = ScoreWindowSpec(spec_id="w1", score_name="S", rulepack_version="V", components=[])
        data = w.model_dump_json()
        restored = ScoreWindowSpec.model_validate_json(data)
        assert restored.spec_id == w.spec_id


# --- FacilityUnitProfile ---
class TestFacilityUnitProfile:
    def test_normal_construction(self):
        p = FacilityUnitProfile(
            profile_id="p1",
            organization_id="org-1",
            facility_id="fac-1",
            concept_units={"PaO2": "mmHg"},
            unit_stability={"PaO2": True},
            version="1.0",
        )
        assert p.organization_id == "org-1"

    def test_frozen(self):
        p = FacilityUnitProfile(
            profile_id="p1", organization_id="o", facility_id="f", concept_units={}, unit_stability={}
        )
        with pytest.raises(ValidationError):
            p.organization_id = "x"  # type: ignore[misc]

    def test_empty_id_rejected(self):
        with pytest.raises(ValidationError, match="不能为空"):
            FacilityUnitProfile(
                profile_id="", organization_id="o", facility_id="f", concept_units={}, unit_stability={}
            )

    def test_json_roundtrip(self):
        p = FacilityUnitProfile(
            profile_id="p1",
            organization_id="o",
            facility_id="f",
            concept_units={"PaO2": "mmHg"},
            unit_stability={"PaO2": True},
        )
        data = p.model_dump_json()
        restored = FacilityUnitProfile.model_validate_json(data)
        assert restored.profile_id == p.profile_id


# --- ConversionRule ---
class TestConversionRule:
    def test_normal_construction(self):
        r = ConversionRule(
            rule_id="r1",
            concept="PaO2",
            source_unit="kPa",
            target_unit="mmHg",
            factor=7.50062,
            reference="1 kPa = 7.50062 mmHg",
        )
        assert r.factor == 7.50062

    def test_frozen(self):
        r = ConversionRule(rule_id="r1", concept="c", source_unit="a", target_unit="b", factor=1.0)
        with pytest.raises(ValidationError):
            r.factor = 2.0  # type: ignore[misc]

    def test_empty_id_rejected(self):
        with pytest.raises(ValidationError, match="不能为空"):
            ConversionRule(rule_id="", concept="c", source_unit="a", target_unit="b", factor=1.0)

    def test_json_roundtrip(self):
        r = ConversionRule(rule_id="r1", concept="c", source_unit="a", target_unit="b", factor=1.0)
        data = r.model_dump_json()
        restored = ConversionRule.model_validate_json(data)
        assert restored.rule_id == r.rule_id


# --- ResolvedIdentity ---
class TestResolvedIdentity:
    def test_normal_construction(self):
        r = ResolvedIdentity(
            patient_id="p1",
            encounter_id="e1",
            organization_id="org-1",
            facility_id="fac-1",
            resolution_rule="hispid_to_patient",
        )
        assert r.patient_id == "p1"

    def test_frozen(self):
        r = ResolvedIdentity(patient_id="p1", organization_id="o", facility_id="f", resolution_rule="r")
        with pytest.raises(ValidationError):
            r.patient_id = "x"  # type: ignore[misc]

    def test_empty_id_rejected(self):
        with pytest.raises(ValidationError, match="不能为空"):
            ResolvedIdentity(patient_id="", organization_id="o", facility_id="f", resolution_rule="r")

    def test_json_roundtrip(self):
        r = ResolvedIdentity(patient_id="p1", organization_id="o", facility_id="f", resolution_rule="r")
        data = r.model_dump_json()
        restored = ResolvedIdentity.model_validate_json(data)
        assert restored.patient_id == r.patient_id
