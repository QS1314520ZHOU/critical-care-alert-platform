# SOFA-2 Official Rule Extraction Document

This document records the exact rules, thresholds, footnotes, and mathematical definitions extracted from the corrected JAMA main paper (Table 2 & Footnotes a-q) and consensus statement.

## 1. General & Time Rules

- **Total Score Range**: 0 to 24 points (sum of worst scores from each of the 6 organ systems within a 24-hour window).
- **Deterioration Duration Requirement**: Short transient changes (<1 hour) do not score. Deterioration must extend >1 hour (e.g. hypoxemia during tracheal suctioning, transient hypotension during sedation bolus, quickly reverted cardiac arrest are excluded).
- **Day 1 Pre-ICU Data**: Recent laboratory test results (<6 hours prior to ICU admission) may be used for Day 1 SOFA-2 calculation. Pre-ICU data must be explicitly tagged with source.
- **Evaluation Cutoff**: Observations after `evaluation_time` must NOT be used.
- **Timezone Awareness**: All timestamps must be timezone-aware.
- **Missing Data Recommendations**:
  - Day 1 missing values: General recommendation is 0 points imputation (normal value), distinguishable from actual normal via `imputed=true`.
  - Sequential scoring (Day 2+): Carry Forward Last Observation (LOCF) within the ICU stay interval.
  - Callers must explicitly select a `MissingDataPolicy`.

---

## 2. Six Organ System Scoring Rules

### Brain (Renamed from CNS)

| Points | GCS Scale (Primary) | Motor Response Fallback | Delirium Drug Administration |
| :---: | :--- | :--- | :--- |
| **0** | GCS 15 | Thumbs-up, fist, or peace sign | No delirium treatment |
| **1** | GCS 13–14 | Localizing to pain | Receiving drug treatment for delirium (short- or long-term) even if GCS 15 |
| **2** | GCS 9–12 | Withdrawal to pain | - |
| **3** | GCS 6–8 | Flexion to pain | - |
| **4** | GCS 3–5 | Extension to pain, no response to pain, or generalized myoclonus | - |

- **Sedated Patients**: Use last recorded GCS before sedation. If pre-sedation GCS is unknown, official rule is 0 points (tagged as imputed missing, not actual normal GCS).
- **Motor Fallback**: Use motor domain ONLY when full 3-domain GCS cannot be assessed. Full GCS takes precedence.

### Respiratory

| Points | PaO2/FiO2 Path (mmHg) | SpO2/FiO2 Path (SpO2 < 98%) | Support Requirement | ECMO (Respiratory Indication) |
| :---: | :--- | :--- | :--- | :--- |
| **0** | > 300 | > 300 | None | - |
| **1** | ≤ 300 | ≤ 300 | None | - |
| **2** | ≤ 225 | ≤ 250 | None | - |
| **3** | ≤ 150 | ≤ 200 | Advanced ventilatory support required | - |
| **4** | ≤ 75 | ≤ 120 | Advanced ventilatory support required | Scored 4 (regardless of P/F ratio) |

- **Advanced Ventilatory Support Defined**: High-flow nasal cannula (HFNC), CPAP, BiPAP, NIV, invasive mechanical ventilation (IMV), or long-term home ventilation.
- **Support Exception**: Without advanced support, maximum score is 2 points unless support is (1) unavailable due to resource limitations or (2) withheld due to ceiling of treatment (requires structured reason).
- **SpO2/FiO2 Alternative**: Used ONLY when PaO2/FiO2 is unavailable and SpO2 < 98%.
- **ECMO Indications**:
  - Respiratory indication: Respiratory = 4; Cardiovascular = unaffected.
  - Cardiovascular indication: Respiratory = 4 AND Cardiovascular = 4.
  - Unknown indication: Cannot guess.

### Hemostasis (Renamed from Coagulation)

| Points | Platelet Count (×10³/μL) | Platelet Count (SI: 10⁹/L) |
| :---: | :--- | :--- |
| **0** | > 150 | > 150 |
| **1** | > 100 and ≤ 150 | > 100 and ≤ 150 |
| **2** | > 80 and ≤ 100 | > 80 and ≤ 100 |
| **3** | > 50 and ≤ 80 | > 50 and ≤ 80 |
| **4** | ≤ 50 | ≤ 50 |

- **Note**: Exact tests for 50, 80, 100, 150. Units standardized to ×10³/μL. Completely distinct from classic SOFA (20/50/100/150).

### Liver (Renamed from Hepatic)

| Points | Total Bilirubin (mg/dL) | Total Bilirubin (μmol/L) |
| :---: | :--- | :--- |
| **0** | ≤ 1.20 | ≤ 20.6 |
| **1** | > 1.20 and ≤ 3.0 | > 20.6 and ≤ 51.3 |
| **2** | > 3.0 and ≤ 6.0 | > 51.3 and ≤ 102.6 |
| **3** | > 6.0 and ≤ 12.0 | > 102.6 and ≤ 205 |
| **4** | > 12.0 | > 205 |

- **Canonical Unit**: Total Bilirubin mg/dL with SI equivalent (conversion factor: mg/dL × 17.104 = μmol/L).

### Kidney (Renamed from Renal)

| Points | Creatinine (mg/dL) | Creatinine (μmol/L) | Urine Output (mL/kg/h) | RRT Condition |
| :---: | :--- | :--- | :--- | :--- |
| **0** | ≤ 1.20 | ≤ 110 | - | - |
| **1** | > 1.20 to ≤ 2.0 | > 110 to ≤ 170 | < 0.5 for 6–12 h | - |
| **2** | > 2.0 to ≤ 3.50 | > 170 to ≤ 300 | < 0.5 for ≥ 12 h | - |
| **3** | > 3.50 | > 300 | < 0.3 for ≥ 24 h OR Anuria (0 mL) for ≥ 12 h | - |
| **4** | - | - | - | Receiving RRT (for renal cause/chronic) OR fulfills RRT criteria (Cr >1.2 or UO <0.3 for >6h AND (K ≥6.0 or (pH ≤7.20 AND HCO3 ≤12))) but not started due to ceiling/unavailability/delay |

- `kidney_score = max(creatinine_score, urine_output_score, rrt_score)`
- Intermittent RRT on non-treatment days continues to score 4 until RRT is explicitly terminated. Non-renal RRT (toxins/cytokines removal) does NOT score 4.

### Cardiovascular

| Points | Vasopressor / Inotrope Dose (NE + Epi Base Equivalent) | Standalone Dopamine (μg/kg/min) | Mechanical Support / MAP |
| :---: | :--- | :--- | :--- |
| **0** | None | None | MAP ≥ 70 mmHg |
| **1** | None | None | MAP < 70 mmHg |
| **2** | Sum of NE + Epi ≤ 0.2 μg/kg/min OR any dose of other vasopressor/inotrope | ≤ 20 | MAP 50–59 mmHg (Alternative path only) |
| **3** | Sum of NE + Epi > 0.2 to ≤ 0.4 μg/kg/min OR NE+Epi ≤ 0.2 WITH other vasopressor/inotrope | > 20 to ≤ 40 | MAP 40–49 mmHg (Alternative path only) |
| **4** | Sum of NE + Epi > 0.4 μg/kg/min OR NE+Epi > 0.2 to ≤ 0.4 WITH other vasopressor/inotrope | > 40 | Mechanical circulatory support (VA-ECMO, IABP, LVAD, Impella) OR MAP < 40 mmHg (Alternative path only) |

- **Continuous Infusion**: Vasopressors score ONLY if given by continuous IV infusion for at least 1 hour. Bolus doses and short resuscitation pushes do NOT score.
- **Norepinephrine Base Equivalence**: 1 mg NE base = 2.0 mg bitartrate monohydrate = 1.89 mg anhydrous bitartrate = 1.22 mg hydrochloride.
- **MAP Alternative Path**: Used ONLY when vasoactive drugs are unavailable or precluded due to ceiling of treatment (0: ≥70, 1: 60–69, 2: 50–59, 3: 40–49, 4: <40 mmHg). Requires structured reason.
