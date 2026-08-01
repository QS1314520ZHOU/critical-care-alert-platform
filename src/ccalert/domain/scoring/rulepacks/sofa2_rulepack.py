"""SOFA-2 2025 官方规则包。

官方来源:
1. Development and Validation of the Sequential Organ Failure Assessment (SOFA)-2 Score
   JAMA. 2025;334(23):2090-2103. DOI: 10.1001/jama.2025.20516. Corrected Jan 29, 2026.
   Table 2 & Footnotes a-q (Supreme Authority).

2. Rationale and Methodological Approach Underlying the Development of the SOFA-2 Score: A Consensus Statement
   JAMA Network Open. 2025;8(10):e2545040. DOI: 10.1001/jamanetworkopen.2025.45040. Corrected Jan 26, 2026.

score_variant: sofa_2_2025
rulepack_id: sofa-2-2025
rulepack_version: sofa-2-2025.1
"""

from __future__ import annotations

from typing import Any

from . import RulepackConfig, load_rulepack

SOFA_2_2025_CONFIG: dict[str, Any] = {
    "rulepack_id": "sofa-2-2025",
    "score_name": "SOFA",
    "score_variant": "sofa_2_2025",
    "rulepack_version": "sofa-2-2025.1",
    "schema_version": "1.0",
    "reference_year": 2025,
    "authority": "SOFA-2 Working Group (Ranzani et al.)",
    "authority_reference": (
        "Development and Validation of the Sequential Organ Failure Assessment (SOFA)-2 Score. "
        "JAMA. 2025;334(23):2090-2103. DOI: 10.1001/jama.2025.20516. "
        "Corrected 2026-01-29."
    ),
    "authority_url": "https://jamanetwork.com/journals/jama/fullarticle/2840822",
    "authority_doi": "10.1001/jama.2025.20516",
    "methodology_reference": (
        "Rationale and Methodological Approach Underlying the Development of the "
        "Sequential Organ Failure Assessment (SOFA)-2 Score: A Consensus Statement. "
        "JAMA Network Open, 2025. DOI: 10.1001/jamanetworkopen.2025.45040. "
        "Corrected 2026-01-26."
    ),
    "methodology_doi": "10.1001/jamanetworkopen.2025.45040",
    "revision_date": "2026-01-29",
    "clinical_approval_status": "not_approved",
    "lifecycle_status": "experimental",
    "verification_status": "technical_verified",
    "executable": True,
    "rulepack_completeness": 1.0,
    "applicable_care_settings": ["icu"],
    "applicable_population": "adult critically ill ICU patients",
    "exclusion_conditions": [
        "pediatric_patients_under_18",
        "emergency_department_unvalidated",
        "general_ward_unvalidated",
    ],
    "canonical_units": {
        "pao2": "mmHg",
        "spo2": "%",
        "fio2": "fraction",
        "platelets": "10^9/L",
        "bilirubin": "mg/dL",
        "map": "mmHg",
        "vasopressor_dose": "μg/kg/min",
        "gcs": "score",
        "creatinine": "mg/dL",
        "urine_output": "mL/kg/h",
    },
    "components": [
        {
            "name": "brain",
            "display_name": "Brain (SOFA-2)",
            "codes": ["param_score_gcs_obs", "gcsScore", "GCS"],
            "unit_concept": "gcs",
            "required_unit": "score",
            "lookback_hours": 24,
            "max_staleness_hours": 8,
            "aggregation": "worst",
            "missing_policy": "require",
            "description": (
                "GCS 15(0), 13-14(1), 9-12(2), 6-8(3), 3-5(4). Delirium treatment meds score at least 1 point "
                "even if GCS 15. Pre-sedation GCS used for sedated patients. "
                "Motor response fallback mapped per Table 2."
            ),
            "thresholds": [
                {"low": 15, "high": 15, "score": 0},
                {"low": 13, "high": 14, "score": 1},
                {"low": 9, "high": 12, "score": 2},
                {"low": 6, "high": 8, "score": 3},
                {"low": 3, "high": 5, "score": 4},
            ],
            "source_table": "JAMA Main Paper Table 2",
            "source_page": "8",
            "verification_status": "technical_verified",
        },
        {
            "name": "respiratory",
            "display_name": "Respiratory (SOFA-2)",
            "codes": ["param_PaO2", "PaO2", "param_FiO2", "FiO2", "SpO2"],
            "unit_concept": "pao2_fio2_ratio",
            "required_unit": "mmHg/fraction",
            "lookback_hours": 24,
            "max_staleness_hours": 4,
            "aggregation": "worst",
            "missing_policy": "require",
            "description": (
                "PaO2/FiO2 >300(0), <=300(1), <=225(2), <=150+support(3), <=75+support or ECMO(4). "
                "Alternative SpO2/FiO2 only if PaO2 unavailable and SpO2<98%. Advanced ventilatory support required "
                "for 3-4 points unless unavailable or precluded by ceiling."
            ),
            "thresholds": [
                {"low": 300.001, "high": 9999, "score": 0},
                {"low": 225.001, "high": 300, "score": 1},
                {"low": 150.001, "high": 225, "score": 2},
                {"low": 75.001, "high": 150, "score": 3},
                {"low": 0, "high": 75, "score": 4},
            ],
            "source_table": "JAMA Main Paper Table 2",
            "source_page": "8",
            "verification_status": "technical_verified",
        },
        {
            "name": "hemostasis",
            "display_name": "Hemostasis (SOFA-2)",
            "codes": ["PLT", "platelets"],
            "unit_concept": "platelets",
            "required_unit": "10^9/L",
            "lookback_hours": 24,
            "max_staleness_hours": 12,
            "aggregation": "worst",
            "missing_policy": "require",
            "description": "Platelets >150(0), 101-150(1), 81-100(2), 51-80(3), <=50(4) x 10^3/uL.",
            "thresholds": [
                {"low": 150.001, "high": 9999, "score": 0},
                {"low": 100.001, "high": 150, "score": 1},
                {"low": 80.001, "high": 100, "score": 2},
                {"low": 50.001, "high": 80, "score": 3},
                {"low": 0, "high": 50, "score": 4},
            ],
            "source_table": "JAMA Main Paper Table 2",
            "source_page": "8",
            "verification_status": "technical_verified",
        },
        {
            "name": "liver",
            "display_name": "Liver (SOFA-2)",
            "codes": ["TBIL", "bilirubin"],
            "unit_concept": "bilirubin",
            "required_unit": "mg/dL",
            "lookback_hours": 24,
            "max_staleness_hours": 12,
            "aggregation": "worst",
            "missing_policy": "require",
            "description": "Total bilirubin <=1.20(0), 1.21-3.0(1), 3.01-6.0(2), 6.01-12.0(3), >12.0(4) mg/dL.",
            "thresholds": [
                {"low": 0, "high": 1.20, "score": 0},
                {"low": 1.201, "high": 3.0, "score": 1},
                {"low": 3.001, "high": 6.0, "score": 2},
                {"low": 6.001, "high": 12.0, "score": 3},
                {"low": 12.001, "high": 999, "score": 4},
            ],
            "source_table": "JAMA Main Paper Table 2",
            "source_page": "8",
            "verification_status": "technical_verified",
        },
        {
            "name": "kidney",
            "display_name": "Kidney (SOFA-2)",
            "codes": ["CREA", "creatinine", "urine_output"],
            "unit_concept": "creatinine_or_urine",
            "required_unit": "mg/dL or mL/kg/h",
            "lookback_hours": 24,
            "max_staleness_hours": 12,
            "aggregation": "worst",
            "missing_policy": "require",
            "description": (
                "Creatinine <=1.2(0), 1.21-2.0(1), 2.01-3.5(2), >3.5(3). UO <0.5 for 6-12h(1), "
                "<0.5 for >=12h(2), <0.3 for >=24h or anuria for >=12h(3). Receiving RRT (for renal cause/chronic) "
                "or criteria met with ceiling/delay(4)."
            ),
            "thresholds": [
                {"low": 0, "high": 1.20, "score": 0},
                {"low": 1.201, "high": 2.0, "score": 1},
                {"low": 2.001, "high": 3.50, "score": 2},
                {"low": 3.501, "high": 999, "score": 3},
            ],
            "source_table": "JAMA Main Paper Table 2",
            "source_page": "8",
            "verification_status": "technical_verified",
        },
        {
            "name": "cardiovascular",
            "display_name": "Cardiovascular (SOFA-2)",
            "codes": ["MAP", "mean_arterial_pressure", "norepinephrine_dose", "epinephrine_dose", "dopamine_dose"],
            "unit_concept": "vasopressor_dose",
            "required_unit": "μg/kg/min",
            "lookback_hours": 24,
            "max_staleness_hours": 1,
            "aggregation": "worst",
            "missing_policy": "require",
            "description": (
                "MAP>=70 and no pressors(0), MAP<70 and no pressors(1), NE+Epi sum <=0.2 or any other pressor(2), "
                "NE+Epi >0.2 to <=0.4 or NE+Epi <=0.2 with other pressor(3), NE+Epi >0.4 or NE+Epi >0.2-0.4 "
                "with other pressor or mechanical circulatory support(4). "
                "Standalone dopamine: <=20(2), >20-40(3), >40(4)."
            ),
            "thresholds": [
                {"low": 0, "high": 0, "score": 0},
                {"low": 0.001, "high": 0.20, "score": 2},
                {"low": 0.201, "high": 0.40, "score": 3},
                {"low": 0.401, "high": 999, "score": 4},
            ],
            "map_thresholds": [
                {"low": 70, "high": 999, "score": 0},
                {"low": 0, "high": 69.9, "score": 1},
            ],
            "source_table": "JAMA Main Paper Table 2",
            "source_page": "8",
            "verification_status": "technical_verified",
        },
    ],
    "window_spec_id": "sofa-2-2025-window-1.0",
    "missing_data_policy": "official_day1_normal_imputation",
    "blocked_reasons": [],
    "official_material_status": {
        "main_article_accessible": True,
        "scoring_table_accessible": True,
        "supplemental_accessible": True,
        "revision_checked": True,
        "all_6_organs_verified": True,
        "units_verified": True,
        "time_windows_verified": True,
        "organ_support_conditions_verified": True,
        "source_tables_located": True,
        "independent_verification_done": True,
    },
}


def get_sofa2_rulepack() -> RulepackConfig:
    """加载 SOFA-2 2025 规则包。"""
    return load_rulepack(SOFA_2_2025_CONFIG, mode="experimental")


def is_sofa2_ready() -> bool:
    """检查 SOFA-2 规则包是否已就绪可执行。

    必须同时满足:
    1. executable=True
    2. 所有 6 个组件阈值非空
    3. verification_status == "technical_verified"
    """
    rp = get_sofa2_rulepack()
    if not rp.executable:
        return False
    if rp.verification_status != "technical_verified":
        return False
    if len(rp.components) != 6:
        return False
    return all(comp.thresholds for comp in rp.components)
