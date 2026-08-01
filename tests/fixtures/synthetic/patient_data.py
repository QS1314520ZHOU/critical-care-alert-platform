"""合成患者数据。全部为虚构数据，不包含任何真实患者信息。"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from ccalert.domain.device import DeviceBinding
from ccalert.domain.enums import (
    DataQuality,
    ObservationCategory,
)
from ccalert.domain.medication import MedicationAdministration, MedicationOrder
from ccalert.domain.observation import Observation
from ccalert.domain.patient_context import PatientContext

# 虚构时间基准
BASE_TIME = datetime(2025, 6, 15, 10, 0, 0, tzinfo=UTC)


def make_synthetic_patient() -> PatientContext:
    """合成正常患者。"""
    return PatientContext(
        organization_id="org-demo",
        facility_id="fac-main",
        patient_id="pat-synth-001",
        encounter_id="enc-synth-001",
        encounter_type="icu",
        location_id="loc-icu-01",
        location_type="icu",
        dept_code="ICU",
        ward_code="ICU-1",
        bed_code="B01",
        admission_time=BASE_TIME - timedelta(days=2),
        location_admission_time=BASE_TIME - timedelta(days=1),
        snapshot_time=BASE_TIME,
        age=65,
        sex="M",
        weight_kg=70.0,
    )


def make_synthetic_vitals() -> list[Observation]:
    """合成正常生命体征序列。"""
    t = BASE_TIME - timedelta(hours=4)
    return [
        Observation(
            category=ObservationCategory.VITAL_SIGN,
            code="param_HR",
            display_name="心率",
            value_number=82.0,
            unit="bpm",
            observed_at=t + timedelta(minutes=i * 30),
            source_system="smartcare",
        )
        for i in range(8)
    ] + [
        Observation(
            category=ObservationCategory.VITAL_SIGN,
            code="param_spo2",
            display_name="血氧饱和度",
            value_number=97.0,
            unit="%",
            observed_at=t + timedelta(minutes=i * 30),
            source_system="smartcare",
        )
        for i in range(8)
    ]


def make_synthetic_labs() -> list[Observation]:
    """合成检验结果。"""
    return [
        Observation(
            category=ObservationCategory.LABORATORY,
            code="CREA",
            display_name="肌酐",
            value_number=88.0,
            unit="μmol/L",
            observed_at=BASE_TIME - timedelta(hours=6),
            source_system="datacenter",
            source_record_id="exam-synth-001",
        ),
        Observation(
            category=ObservationCategory.LABORATORY,
            code="PLT",
            display_name="血小板",
            value_number=220.0,
            unit="10^9/L",
            observed_at=BASE_TIME - timedelta(hours=6),
            source_system="datacenter",
            source_record_id="exam-synth-002",
        ),
        Observation(
            category=ObservationCategory.LABORATORY,
            code="TBIL",
            display_name="总胆红素",
            value_number=15.0,
            unit="μmol/L",
            observed_at=BASE_TIME - timedelta(hours=6),
            source_system="datacenter",
            source_record_id="exam-synth-003",
        ),
        Observation(
            category=ObservationCategory.LABORATORY,
            code="LAC",
            display_name="乳酸",
            value_number=1.8,
            unit="mmol/L",
            observed_at=BASE_TIME - timedelta(hours=3),
            source_system="datacenter",
            source_record_id="exam-synth-004",
        ),
    ]


def make_synthetic_missing_vitals() -> list[Observation]:
    """合成关键值缺失的生命体征。"""
    return [
        Observation(
            category=ObservationCategory.VITAL_SIGN,
            code="param_HR",
            display_name="心率",
            value_number=82.0,
            unit="bpm",
            observed_at=BASE_TIME - timedelta(hours=1),
            source_system="smartcare",
        ),
        # SpO2 缺失
    ]


def make_synthetic_stale_vitals() -> list[Observation]:
    """合成数据陈旧超过 max_staleness 的生命体征。"""
    return [
        Observation(
            category=ObservationCategory.VITAL_SIGN,
            code="param_HR",
            display_name="心率",
            value_number=82.0,
            unit="bpm",
            observed_at=BASE_TIME - timedelta(hours=12),  # 超过 1 小时陈旧度
            source_system="smartcare",
            data_quality=DataQuality.STALE,
        ),
    ]


def make_synthetic_fio2_fraction() -> Observation:
    """合成 FiO2 小数表达。"""
    return Observation(
        category=ObservationCategory.DEVICE_PARAMETER,
        code="param_FiO2",
        display_name="吸入氧浓度",
        value_number=0.40,
        unit="fraction",
        observed_at=BASE_TIME - timedelta(hours=1),
        source_system="smartcare",
    )


def make_synthetic_fio2_percent() -> Observation:
    """合成 FiO2 百分数表达。"""
    return Observation(
        category=ObservationCategory.DEVICE_PARAMETER,
        code="param_FiO2",
        display_name="吸入氧浓度",
        value_number=40.0,
        unit="%",
        observed_at=BASE_TIME - timedelta(hours=1),
        source_system="smartcare",
    )


def make_synthetic_device_binding() -> list[DeviceBinding]:
    """合成设备绑定。"""
    return [
        DeviceBinding(
            binding_id="bind-synth-001",
            patient_id="pat-synth-001",
            device_type="monitor",
            device_id="dev-monitor-001",
            bind_time=BASE_TIME - timedelta(days=1),
            source_system="smartcare",
        ),
        DeviceBinding(
            binding_id="bind-synth-002",
            patient_id="pat-synth-001",
            device_type="vent",
            device_id="dev-vent-001",
            bind_time=BASE_TIME - timedelta(hours=12),
            source_system="smartcare",
        ),
    ]


def make_synthetic_medication_order() -> list[MedicationOrder]:
    """合成用药医嘱。"""
    return [
        MedicationOrder(
            order_id="order-synth-001",
            patient_id="pat-synth-001",
            drug_name="去甲肾上腺素",
            dose="0.1",
            dose_unit="μg/kg/min",
            route="静脉泵入",
            start_time=BASE_TIME - timedelta(hours=8),
            status="active",
            source_system="smartcare",
        ),
    ]


def make_synthetic_medication_admin() -> list[MedicationAdministration]:
    """合成用药执行记录。"""
    return [
        MedicationAdministration(
            administration_id="admin-synth-001",
            patient_id="pat-synth-001",
            order_id="order-synth-001",
            drug_name="去甲肾上腺素",
            dose_given="0.1",
            dose_unit="μg/kg/min",
            route="静脉泵入",
            execute_time=BASE_TIME - timedelta(hours=7),
            source_system="smartcare",
        ),
    ]
