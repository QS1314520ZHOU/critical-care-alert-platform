# SOFA-2 Official Source Manifest

This manifest documents the four verified local PDF files containing official materials for the Sequential Organ Failure Assessment 2 (SOFA-2) score.

> [!NOTE]
> All PDF files are located in `local-references/sofa-2/` which is maintained in `.gitignore`. PDF files and local manifest files containing raw PDFs are NOT committed to Git repository.

## Material Inventory

| Logical Filename | Title | DOI | Publication Date | Correction Date | SHA-256 Hash | Location / Scope | Summary |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `jama-sofa2-2025-supplement-1-methodology-sap.pdf` | Development and Validation of the Sequential Organ Failure Assessment (SOFA)-2 Score | `10.1001/jama.2025.20516` | October 29, 2025 | January 29, 2026 | `2b1680689274e4984a1b4300a93d670f8d723deb1a891584c3d4c11ed3ef9855` | JAMA Main Paper, Page 8 (Table 2) & Footnotes | Supreme authority for final SOFA-2 score categories, 6 organ systems, exact thresholds, and footnotes. |
| `jamanetworkopen-sofa2-consensus-2025-corrected-main.pdf` | Rationale and Methodological Approach Underlying the Development of the SOFA-2 Score: A Consensus Statement | `10.1001/jamanetworkopen.2025.45040` | October 29, 2025 | January 26, 2026 (Tables 3&4), March 4, 2026 | `87ea0ff6d53d946aace97a29b88828dfc3fecd7b42420ef32e4b6dc085d76307` | Consensus Statement Main Text, Pages 8-9 (Tables 3 & 4) | Detailed consensus rationale, organ dysfunction definitions, alternative pathways, missing data rules, and differences from SOFA-1. |
| `jama-sofa2-2025-corrected-main.pdf` | SOFA-2 Methodology & Statistical Analysis Plan (SAP v3.1) | N/A (Protocol document) | October 2024 / July-August 2025 | January 29, 2026 | `ccd188c94933b948cf5e9997775a9757f577398c99c0d66e9314ff18d2086961` | Protocol & Statistical Analysis Plan | Data harmonization plan, GAM modeling methods, meta-analysis specifications, and early draft definitions. |
| `jamanetworkopen-sofa2-consensus-supplement-1.pdf` | Supplemental Online Content for SOFA-2 Consensus Statement | `10.1001/jamanetworkopen.2025.45040` | October 29, 2025 | N/A | `257c7780ba2877d6bc58799827e468a9eeff55cc9722f979f667abf94eee32a3` | Consensus Supplement 1 (eTables 1-10, eFigures 1-3) | Expert panel voting details, mDelphi synthesis, eTable 3 issues highlighted during development stages. |

## Authority Hierarchy Rules

In accordance with official governance guidelines:
1. **Primary Authority**: Corrected JAMA Main Paper Table 2 and footnotes (`jama-sofa2-2025-supplement-1-methodology-sap.pdf`).
2. **Secondary Authority**: Corrected JAMA Network Open Methodology Consensus Main Text (`jamanetworkopen-sofa2-consensus-2025-corrected-main.pdf`).
3. **Tertiary Authority**: JAMA Supplement 1 Methodology & SAP v3.1 (`jama-sofa2-2025-corrected-main.pdf`).
4. **Quaternary Authority**: JAMA Network Open Consensus Supplement 1 (`jamanetworkopen-sofa2-consensus-supplement-1.pdf`).

> [!IMPORTANT]
> If any discrepancies exist between materials, Table 2 of the corrected JAMA main paper is the supreme authority. Early candidate/draft proposals in supplements MUST NOT override final Table 2.
