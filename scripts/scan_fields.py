"""一次性分析脚本：提取核心集合的字段访问模式。"""

from __future__ import annotations

import re
from pathlib import Path

BACKEND = Path(r"D:\icu-alert-system\backend\app")
TARGET_COLS = {
    "patient",
    "bedside",
    "deviceCap",
    "deviceBind",
    "deviceOnline",
    "drugExe",
    "tubeExe",
    "score",
    "bGATemp",
    "nurseRecords",
    "VI_ICU_EXAM_ITEM",
    "VI_ICU_ZYYZ",
}


def extract_fields_from_code(content: str, col: str) -> dict:
    """从代码中提取集合的字段访问。"""
    fields = {
        "query_fields": set(),
        "result_fields": set(),
        "sort_fields": set(),
        "projection_fields": set(),
    }

    # 匹配 .col("xxx") 或 .dc_col("xxx") 后续的查询
    patterns = [
        # find/find_one 查询中的字典键
        rf'\.col\(["\']({col})["\']\)\.find(?:_one)?\(\s*\{{([^}}]*)\}}',
        rf'\.dc_col\(["\']({col})["\']\)\.find(?:_one)?\(\s*\{{([^}}]*)\}}',
    ]

    for pat_str in patterns:
        for m in re.finditer(pat_str, content, re.DOTALL):
            query_text = m.group(2)
            # 提取字典键
            for key_match in re.finditer(r'["\'](\w+)["\']\s*:', query_text):
                fields["query_fields"].add(key_match.group(1))

    # 匹配 doc.get("field") 或 doc["field"]
    get_patterns = [
        r'\.get\(["\'](\w+)["\']',
        r'\[["\'](\w+)["\']\]',
    ]
    for pat_str in get_patterns:
        for m in re.finditer(pat_str, content):
            fields["result_fields"].add(m.group(1))

    # 匹配 sort
    sort_pattern = r'\.sort\(\[?["\'](\w+)["\']'
    for m in re.finditer(sort_pattern, content):
        fields["sort_fields"].add(m.group(1))

    # 匹配投影 {"field": 1}
    proj_pattern = r"\.find\([^)]+,\s*\{([^}]+)\}"
    for m in re.finditer(proj_pattern, content):
        proj_text = m.group(1)
        for key_match in re.finditer(r'["\'](\w+)["\']\s*:', proj_text):
            fields["projection_fields"].add(key_match.group(1))

    return fields


def main():
    all_fields: dict[str, dict] = {}

    for col in TARGET_COLS:
        all_fields[col] = {
            "query_fields": set(),
            "result_fields": set(),
            "sort_fields": set(),
            "projection_fields": set(),
            "files": set(),
        }

    for py_file in BACKEND.rglob("*.py"):
        try:
            content = py_file.read_text(encoding="utf-8")
        except Exception:
            continue
        rel = str(py_file.relative_to(BACKEND.parent.parent))
        for col in TARGET_COLS:
            if col in content:
                all_fields[col]["files"].add(rel)
                fields = extract_fields_from_code(content, col)
                for k in fields:
                    all_fields[col][k].update(fields[k])

    for col, data in sorted(all_fields.items()):
        print(f"\n=== {col} ===")
        print(f"  files: {len(data['files'])}")
        print(f"  query_fields: {sorted(data['query_fields'])}")
        print(f"  result_fields: {sorted(data['result_fields'])}")
        print(f"  sort_fields: {sorted(data['sort_fields'])}")
        print(f"  projection_fields: {sorted(data['projection_fields'])}")


if __name__ == "__main__":
    main()
