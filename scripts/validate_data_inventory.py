"""CI 校验脚本：数据盘点文档一致性检查。"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

ROOT = Path(r"D:\critical-care-alert-platform")
INV = ROOT / "docs" / "data-inventory"

PII_PATTERNS = [
    re.compile(r"1[3-9]\d{9}"),  # 手机号
    re.compile(r"\d{17}[\dXx]"),  # 身份证
    re.compile(r"MRN[:\s]*\d{6,}", re.IGNORECASE),  # MRN
]


def load_yaml(path: Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def check_file_exists(path: Path, errors: list[str]) -> bool:
    if not path.exists():
        errors.append(f"文件不存在: {path}")
        return False
    return True


def check_pii(text: str, filepath: str, errors: list[str]) -> None:
    for pat in PII_PATTERNS:
        if pat.search(text):
            errors.append(f"PII 疑似: {filepath}")


def main() -> int:
    errors: list[str] = []

    # 1. 文件存在性
    required_files = [
        "source-catalog.md",
        "source-catalog.yaml",
        "collection-access-matrix.md",
        "identity-crosswalk.md",
        "canonical-field-mapping.md",
        "canonical-field-mapping.yaml",
        "time-semantics.md",
        "data-quality-rules.md",
        "device-binding-analysis.md",
        "adapter-implementation-plan.md",
        "open-questions.md",
        "hospital-confirmation-checklist.md",
    ]
    for name in required_files:
        check_file_exists(INV / name, errors)

    # 2. YAML 语法
    catalog = load_yaml(INV / "source-catalog.yaml")
    mapping_data = load_yaml(INV / "canonical-field-mapping.yaml")

    # 3. 集合数量一致性
    sc = catalog.get("smartcare_collections", {})
    a_level = len(sc.get("clinical_source", [])) + len(sc.get("platform_business", [])) + len(sc.get("ai_research", []))
    b_level = len(sc.get("b_level_evidence", []))
    total_sc = a_level + b_level
    dc_count = len(catalog.get("datacenter_collections", []))
    mapping_count = len(mapping_data.get("mappings", []))

    print(f"SmartCare A级: {a_level}, B级: {b_level}, 合计: {total_sc}")
    print(f"DataCenter: {dc_count}")
    print(f"字段映射: {mapping_count}")

    # 4. 检查每条映射必须包含的字段
    required_mapping_fields = {
        "source_system",
        "source_collection",
        "source_field",
        "source_type",
        "target_object",
        "target_field",
        "required",
        "evidence_level",
    }
    for i, m in enumerate(mapping_data.get("mappings", [])):
        missing = required_mapping_fields - set(m.keys())
        if missing:
            errors.append(f"映射 #{i + 1} 缺少字段: {missing}")

    # 5. PII 检查
    for md_file in INV.glob("*.md"):
        text = md_file.read_text(encoding="utf-8")
        check_pii(text, str(md_file), errors)

    # 6. 输出结果
    if errors:
        print(f"\nFAILED: {len(errors)} errors found:")
        for e in errors:
            print(f"  - {e}")
        return 1

    print("\nAll checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
