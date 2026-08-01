# SOFA-2 Clinical Review Checklist

This checklist documents items verified during technical implementation and items requiring explicit human clinical review prior to any clinical deployment.

## Technical Verification Status (Completed by AI Agent)

- [x] **Six Organ System Rules**: All 6 organ systems (Brain, Respiratory, Hemostasis, Liver, Kidney, Cardiovascular) implemented per Table 2.
- [x] **Threshold Boundaries**: Exact numeric threshold boundaries verified and tested for float precision.
- [x] **Unit Standardizations**: Canonical units and SI equivalents (Bilirubin mg/dL & μmol/L, Creatinine mg/dL & μmol/L, PaO2 mmHg) implemented.
- [x] **Advanced Respiratory Support**: HFNC, CPAP, BiPAP, NIV, IMV, long-term home vent support conditions implemented.
- [x] **ECMO Indication Logic**: Cross-organ scoring by respiratory vs cardiovascular indication implemented.
- [x] **Norepinephrine Base Conversion**: Salt form equivalence factors (monohydrate 2.0, anhydrous 1.89, HCl 1.22) implemented.
- [x] **Kidney RRT & Criteria**: RRT path (4 pts) for renal/chronic RRT and RRT criteria fulfilment implemented.
- [x] **Brain Delirium & Pre-sedation GCS**: Delirium drug administration (+1 pt) and pre-sedation GCS (with imputed missing tag) implemented.
- [x] **Missing Data Policies**: `MissingDataPolicy` enum implemented and isolated.
- [x] **Time Windowing**: 24-hour worst-value aggregation and >1h sustained deterioration filtering implemented.
- [x] **Classic SOFA Isolation**: `classic_sofa_1996` isolated from `sofa_2_2025`.

---

## Items Requiring Human Clinical Review (Clinical Approval Pending)

| # | Review Item | Description | Clinical Approval Status |
| :---: | :--- | :--- | :---: |
| 1 | **Local Data Mapping Feasibility** | Review mapping of local EHR observation codes and medication codes to SOFA-2 concepts. | Pending |
| 2 | **Delirium Drug List** | Approve local ICU formulary drugs designated as "explicitly given to treat delirium" (per PADIS guidelines). | Pending |
| 3 | **Pre-ICU Window (6h)** | Confirm clinical appropriateness of incorporating pre-ICU lab values within 6 hours of admission for Day 1 SOFA-2. | Pending |
| 4 | **Ceiling of Treatment Protocols** | Validate local documentation procedures for recording ceiling of treatment and support unavailability. | Pending |
| 5 | **RRT Indication Classification** | Confirm EHR mapping of RRT indications (renal dysfunction vs non-renal clearance). | Pending |
| 6 | **VA-ECMO vs VV-ECMO Tagging** | Confirm EHR documentation for distinguishing ECMO respiratory vs cardiovascular indications. | Pending |
| 7 | **Vasopressor Salt Form Registry** | Verify local pharmacy formulary salt form definitions for norepinephrine. | Pending |
| 8 | **Missing Data Policy Selection** | Clinical committee selection of missing data policy (`official_day1_normal_imputation` vs `strict_partial`) for bedside displays vs research exports. | Pending |

> [!CAUTION]
> Current status: `verification_status="technical_verified"`, `clinical_approval_status="not_approved"`, `lifecycle_status="experimental"`, `production_allowed=false`.
> MUST NOT be used for real clinical decision-making or production alert generation.
