"""一次性只读分析脚本：扫描 icu-alert-system 中的所有数据访问模式。"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path

BACKEND = Path(r"D:\icu-alert-system\backend\app")

# 匹配模式
COL_PATTERNS = [
    # self.db.col("xxx") / db.col("xxx")
    re.compile(r'\.db\.col\(\s*["\'](\w+)["\']\s*\)'),
    # self.db.dc_col("xxx") / db.dc_col("xxx") / runtime.db.dc_col("xxx")
    re.compile(r'\.db\.dc_col\(\s*["\'](\w+)["\']\s*\)'),
    # database["collection"]
    re.compile(r'database\[\s*["\'](\w+)["\']\s*\]'),
    # .smartcare_db["collection"]
    re.compile(r'smartcare_db\[\s*["\'](\w+)["\']\s*\]'),
    # .datacenter_db["collection"]
    re.compile(r'datacenter_db\[\s*["\'](\w+)["\']\s*\]'),
]

# 操作模式
OP_PATTERNS = {
    "find": re.compile(r"\.find\("),
    "find_one": re.compile(r"\.find_one\("),
    "insert_one": re.compile(r"\.insert_one\("),
    "insert_many": re.compile(r"\.insert_many\("),
    "update_one": re.compile(r"\.update_one\("),
    "update_many": re.compile(r"\.update_many\("),
    "replace_one": re.compile(r"\.replace_one\("),
    "delete_one": re.compile(r"\.delete_one\("),
    "delete_many": re.compile(r"\.delete_many\("),
    "aggregate": re.compile(r"\.aggregate\("),
    "count_documents": re.compile(r"\.count_documents\("),
    "bulk_write": re.compile(r"\.bulk_write\("),
    "distinct": re.compile(r"\.distinct\("),
}

# Redis 模式
REDIS_PATTERNS = [
    re.compile(
        r"redis\.(get|set|delete|publish|subscribe|expire|ttl|hset|hget|lpush|rpush|lpop|blpop|sadd|srem|smembers|incr|decr)\("
    ),
    re.compile(r"self\.redis\.(get|set|delete|publish|expire|hset|hget|lpush|rpush|lpop|blpop)\("),
    re.compile(r"db\.redis\.(get|set|delete|publish|expire|hset|hget|lpush|rpush|lpop|blpop)\("),
]


def scan_file(filepath: Path) -> list[dict]:
    """扫描单个文件的数据访问。"""
    results = []
    try:
        content = filepath.read_text(encoding="utf-8")
    except Exception:
        return results

    lines = content.split("\n")
    rel_path = str(filepath.relative_to(BACKEND.parent.parent))

    for i, line in enumerate(lines, 1):
        stripped = line.strip()

        # 集合访问
        for pat in COL_PATTERNS:
            for m in pat.finditer(stripped):
                col_name = m.group(1)
                # 确定数据库类型
                db_type = "DataCenter" if "dc_col" in pat.pattern or "datacenter" in pat.pattern else "SmartCare"

                # 确定操作类型
                ops = []
                for op_name, op_pat in OP_PATTERNS.items():
                    # 在同一行或后续几行查找操作
                    search_text = stripped[m.end() :]
                    if op_pat.search(search_text):
                        ops.append(op_name)

                results.append(
                    {
                        "file": rel_path,
                        "line": i,
                        "collection": col_name,
                        "database": db_type,
                        "operations": ops if ops else ["(access)"],
                        "code_snippet": stripped[:200],
                    }
                )

        # Redis 访问
        for pat in REDIS_PATTERNS:
            for m in pat.finditer(stripped):
                results.append(
                    {
                        "file": rel_path,
                        "line": i,
                        "collection": "redis",
                        "database": "Redis",
                        "operations": [m.group(1)],
                        "code_snippet": stripped[:200],
                    }
                )

    return results


def main():
    all_results = []
    py_files = list(BACKEND.rglob("*.py"))
    print(f"扫描 {len(py_files)} 个 Python 文件...")

    for f in py_files:
        all_results.extend(scan_file(f))

    # 按集合分组
    by_collection: dict[str, list[dict]] = defaultdict(list)
    for r in all_results:
        key = f"{r['database']}.{r['collection']}"
        by_collection[key].append(r)

    # 输出摘要
    print(f"\n共发现 {len(all_results)} 条数据访问调用")
    print(f"涉及 {len(by_collection)} 个数据源\n")

    # 按数据库分组输出
    smartcare_cols = sorted([k for k in by_collection if k.startswith("SmartCare.")])
    datacenter_cols = sorted([k for k in by_collection if k.startswith("DataCenter.")])
    redis_access = by_collection.get("Redis.redis", [])

    print("=== SmartCare 集合 ===")
    for col_key in smartcare_cols:
        col_name = col_key.split(".", 1)[1]
        entries = by_collection[col_key]
        files = sorted(set(e["file"] for e in entries))
        ops = sorted(set(op for e in entries for op in e["operations"]))
        print(f"  {col_name}: {len(entries)} 次调用, 操作={ops}")
        for f in files[:3]:
            print(f"    - {f}")
        if len(files) > 3:
            print(f"    - ... 共 {len(files)} 个文件")

    print("\n=== DataCenter 集合 ===")
    for col_key in datacenter_cols:
        col_name = col_key.split(".", 1)[1]
        entries = by_collection[col_key]
        files = sorted(set(e["file"] for e in entries))
        ops = sorted(set(op for e in entries for op in e["operations"]))
        print(f"  {col_name}: {len(entries)} 次调用, 操作={ops}")
        for f in files[:3]:
            print(f"    - {f}")

    print("\n=== Redis 访问 ===")
    print(f"  {len(redis_access)} 次调用")

    # 输出 JSON
    output = {
        "total_calls": len(all_results),
        "total_collections": len(by_collection),
        "smartcare_collections": [k.split(".", 1)[1] for k in smartcare_cols],
        "datacenter_collections": [k.split(".", 1)[1] for k in datacenter_cols],
        "redis_calls": len(redis_access),
        "details": {
            k: [
                {
                    "file": e["file"],
                    "line": e["line"],
                    "operations": e["operations"],
                    "snippet": e["code_snippet"][:100],
                }
                for e in v
            ]
            for k, v in by_collection.items()
        },
    }

    out_path = Path(r"D:\critical-care-alert-platform\scripts\data_access_report.json")
    out_path.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n详细报告已写入: {out_path}")


if __name__ == "__main__":
    main()
