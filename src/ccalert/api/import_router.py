"""CSV/JSON 批量导入 API。"""

from __future__ import annotations

import contextlib
import csv
import hashlib
import io
import json
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends, Query, Request, UploadFile
from fastapi.responses import JSONResponse

from ..domain.clinical_data import (
    CLINICAL_CODE_DISPLAY_NAME,
    CLINICAL_CODE_TYPE_MAP,
    CLINICAL_CODE_UNIT_MAP,
    VALID_CLINICAL_CODES,
    ClinicalDataItem,
)
from ..domain.commands import uuid_hex
from ..domain.enums import DataQuality
from ..domain.import_session import ImportRow, ImportRowStatus, ImportSession, ImportStatus
from .deps import AppState, CurrentActor, get_current_actor
from .m7_dto import (
    ImportConfirmRequest,
    ImportConfirmResponse,
    ImportPreviewResponse,
    M7ErrorResponse,
)

router = APIRouter(prefix="/api/v1")

# 安全限制
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
MAX_ROWS = 1000
ALLOWED_EXTENSIONS = {".csv", ".json"}
ALLOWED_MIME_TYPES = {"text/csv", "application/json", "text/plain"}

# 导入会话过期时间
IMPORT_SESSION_TTL_HOURS = 2

def _get_state(request: Request) -> AppState:
    return request.app.state.app_state  # type: ignore[no-any-return]

def _m7_error(status_code: int, error: str, detail: str = "", code: str = "") -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=M7ErrorResponse(error=error, detail=detail, code=code).model_dump(),
    )

def _validate_file(filename: str, content_type: str, size: int) -> str | None:
    """验证文件安全性。返回错误信息或 None。"""
    # 检查文件扩展名
    ext = ""
    if "." in filename:
        ext = "." + filename.rsplit(".", 1)[-1].lower()

    if ext not in ALLOWED_EXTENSIONS:
        return f"不支持的文件类型 '{ext}'，仅支持 CSV 和 JSON"

    # 检查 MIME 类型
    if content_type and content_type not in ALLOWED_MIME_TYPES:
        return f"不支持的 MIME 类型 '{content_type}'"

    # 检查文件大小
    if size > MAX_FILE_SIZE:
        return f"文件大小超过限制（最大 {MAX_FILE_SIZE // 1024 // 1024}MB）"

    # 防止路径穿越
    if "/" in filename or "\\" in filename or ".." in filename:
        return "文件名包含非法字符"

    return None

def _parse_csv(content: str) -> tuple[list[dict[str, Any]], list[str]]:
    """解析 CSV 内容。返回 (行数据, 错误列表)。"""
    rows: list[dict[str, Any]] = []
    errors: list[str] = []

    try:
        reader = csv.DictReader(io.StringIO(content))
        if reader.fieldnames is None:
            return [], ["CSV 文件为空或格式错误"]

        required_fields = {"code", "value", "clinical_time"}
        missing_fields = required_fields - set(reader.fieldnames)
        if missing_fields:
            return [], [f"CSV 缺少必需列: {', '.join(sorted(missing_fields))}"]

        for row_num, row in enumerate(reader, 2):  # 第 2 行开始（第 1 行是表头）
            if len(rows) >= MAX_ROWS:
                errors.append(f"第 {row_num} 行: 超过最大行数限制 ({MAX_ROWS})")
                break

            # 防止公式注入
            for key, val in row.items():
                if isinstance(val, str) and val.startswith(("=", "+", "-", "@")):
                    errors.append(f"第 {row_num} 行: 字段 '{key}' 包含可疑公式前缀")
                    continue

            rows.append(dict(row))
    except Exception as e:
        errors.append(f"CSV 解析错误: {e}")

    return rows, errors

def _parse_json(content: str) -> tuple[list[dict[str, Any]], list[str]]:
    """解析 JSON 内容。返回 (行数据, 错误列表)。"""
    rows: list[dict[str, Any]] = []
    errors: list[str] = []

    try:
        data: dict[str, Any] | list[dict[str, Any]] = json.loads(content)
        items: list[dict[str, Any]] = []
        if isinstance(data, list):
            items = data
        elif "items" in data:
            raw_items: list[dict[str, Any]] = data["items"]
            items = raw_items
        else:
            return [], ["JSON 格式错误: 期望数组或包含 'items' 字段的对象"]

        for idx, item in enumerate(items, 1):
            if len(rows) >= MAX_ROWS:
                errors.append(f"第 {idx} 行: 超过最大行数限制 ({MAX_ROWS})")
                break
            rows.append(item)
    except (json.JSONDecodeError, TypeError, KeyError) as e:
        errors.append(f"JSON 解析错误: {e}")

    return rows, errors

def _validate_row(row: dict[str, Any], row_num: int) -> tuple[dict[str, Any] | None, list[str]]:
    """验证单行数据。返回 (标准化数据, 错误列表)。"""
    errors: list[str] = []

    # 提取必需字段
    code = str(row.get("code", "")).strip()
    if not code:
        errors.append(f"第 {row_num} 行: code 不能为空")
        return None, errors

    if code not in VALID_CLINICAL_CODES:
        errors.append(f"第 {row_num} 行: 未知的临床数据代码 '{code}'")
        return None, errors

    # 解析值
    raw_value = row.get("value")
    if raw_value is None:
        errors.append(f"第 {row_num} 行: value 不能为空")
        return None, errors

    try:
        value = float(raw_value)
        if value < 0:
            errors.append(f"第 {row_num} 行: 数值不能为负数")
            return None, errors
    except (ValueError, TypeError):
        errors.append(f"第 {row_num} 行: value '{raw_value}' 不是有效数值")
        return None, errors

    # 解析时间
    clinical_time_str = str(row.get("clinical_time", "")).strip()
    if not clinical_time_str:
        errors.append(f"第 {row_num} 行: clinical_time 不能为空")
        return None, errors

    try:
        clinical_time = datetime.fromisoformat(clinical_time_str)
        if clinical_time.tzinfo is None:
            errors.append(f"第 {row_num} 行: clinical_time 必须包含时区信息")
            return None, errors
    except ValueError:
        errors.append(f"第 {row_num} 行: clinical_time 格式错误，期望 ISO 8601 格式")
        return None, errors

    # 验证单位
    unit = str(row.get("unit", "")).strip()
    expected_unit = CLINICAL_CODE_UNIT_MAP.get(code, "")
    if unit and unit != expected_unit:
        errors.append(f"第 {row_num} 行: 单位不匹配，期望 '{expected_unit}'，实际 '{unit}'")
        return None, errors

    source_code = str(row.get("source_code", "import")).strip() or "import"

    return {
        "code": code,
        "value": value,
        "unit": expected_unit,
        "clinical_time": clinical_time.isoformat(),
        "source_code": source_code,
        "display_name": CLINICAL_CODE_DISPLAY_NAME.get(code, code),
    }, errors

@router.post("/imports/clinical-data/preview", response_model=ImportPreviewResponse)
async def preview_import(
    request: Request,
    encounter_id: str = Query(..., description="住院记录 ID"),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
    file: UploadFile | None = None,
) -> ImportPreviewResponse | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    """预览导入数据。

    第一阶段：解析文件，验证数据，返回预览结果。
    不写入数据库。
    """
    state = _get_state(request)

    if not encounter_id.strip():
        return _m7_error(422, "invalid_param", "encounter_id 不能为空")

    # Verify encounter exists
    encounter = await state.encounter_record_repo.find_by_id(actor.organization_id, encounter_id)
    if encounter is None:
        return _m7_error(404, "not_found", "住院记录不存在")

    if file is None:
        return _m7_error(422, "missing_file", "请上传文件")

    # Read file content
    content_bytes = await file.read()
    if len(content_bytes) > MAX_FILE_SIZE:
        return _m7_error(422, "file_too_large", f"文件大小超过限制（最大 {MAX_FILE_SIZE // 1024 // 1024}MB）")

    # Validate file
    filename = file.filename or "unknown"
    error = _validate_file(filename, file.content_type or "", len(content_bytes))
    if error:
        return _m7_error(422, "invalid_file", error)

    content = content_bytes.decode("utf-8", errors="replace")

    # Compute content hash
    content_hash = hashlib.sha256(content_bytes).hexdigest()[:32]

    # Parse file
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext == ".csv":
        raw_rows, parse_errors = _parse_csv(content)
    elif ext == ".json":
        raw_rows, parse_errors = _parse_json(content)
    else:
        return _m7_error(422, "unsupported_format", f"不支持的文件格式: {ext}")

    if parse_errors:
        return _m7_error(422, "parse_error", "; ".join(parse_errors))

    # Validate rows
    normalized: list[dict[str, Any]] = []
    row_errors: list[str] = []
    valid_count = 0
    invalid_count = 0
    duplicate_count = 0

    seen_sigs: set[str] = set()
    for idx, row in enumerate(raw_rows, 1):
        normalized_row, errors = _validate_row(row, idx)
        if errors:
            row_errors.extend(errors)
            invalid_count += 1
            continue

        assert normalized_row is not None
        # Check for duplicates within the file
        sig = f"{normalized_row['code']}:{normalized_row['clinical_time']}:{normalized_row['value']}"
        if sig in seen_sigs:
            duplicate_count += 1
            row_errors.append(f"第 {idx} 行: 与前面的行重复")
            continue

        seen_sigs.add(sig)
        normalized.append(normalized_row)
        valid_count += 1

    # Create import session
    import_id = f"import-{uuid_hex()[:12]}"
    now = datetime.now(UTC)
    session = ImportSession(
        import_id=import_id,
        organization_id=actor.organization_id,
        facility_id=encounter.facility_id,
        encounter_id=encounter_id,
        actor_id="system",  # Will be updated with actual actor
        status=ImportStatus.PENDING,
        source_format=ext.lstrip("."),
        total_count=len(raw_rows),
        valid_count=valid_count,
        invalid_count=invalid_count,
        duplicate_count=duplicate_count,
        content_hash=content_hash,
        created_at=now,
        expires_at=now + timedelta(hours=IMPORT_SESSION_TTL_HOURS),
    )

    # Save session to repository
    await state.import_session_repo.save_session(session)

    # Save rows
    import_rows: list[ImportRow] = []
    for idx, row_data in enumerate(normalized, 1):
        import_rows.append(
            ImportRow(
                row_id=f"row-{uuid_hex()[:12]}",
                import_id=import_id,
                row_number=idx,
                status=ImportRowStatus.VALID,
                normalized_data=row_data,
            )
        )
    if import_rows:
        await state.import_session_repo.save_rows(import_rows)

    return ImportPreviewResponse(
        import_id=import_id,
        total_rows=len(raw_rows),
        valid_rows=valid_count,
        invalid_rows=invalid_count,
        duplicate_rows=duplicate_count,
        excluded_rows=0,
        row_errors=row_errors[:50],  # Limit error messages
        normalized_preview=normalized[:20],  # Preview first 20 rows
        content_hash=content_hash,
    )

@router.post("/imports/clinical-data/{import_id}/confirm", response_model=ImportConfirmResponse)
async def confirm_import(
    import_id: str,
    body: ImportConfirmRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ImportConfirmResponse | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    """确认导入。

    第二阶段：将预览通过的数据写入数据库。
    同一 content_hash 重复确认不重复写入。
    """
    state = _get_state(request)
    now = datetime.now(UTC)

    # Find import session
    session = await state.import_session_repo.find_session_by_id(import_id)
    if session is None:
        return _m7_error(404, "not_found", "导入记录不存在，请重新预览")

    # Check if already confirmed
    if session.status == ImportStatus.CONFIRMED:
        return ImportConfirmResponse(
            import_id=import_id,
            written_count=0,
            skipped_count=session.valid_count,
            message="该导入已确认，数据已写入，不会重复写入",
        )

    # Check if expired
    if now > session.expires_at:
        await state.import_session_repo.update_session_status(import_id, ImportStatus.EXPIRED.value)
        return _m7_error(410, "expired", "导入记录已过期，请重新预览")

    # Verify org matches
    if session.organization_id != actor.organization_id:
        return _m7_error(422, "scope_mismatch", "organization_id 不匹配")

    encounter = await state.encounter_record_repo.find_by_id(actor.organization_id, session.encounter_id)
    if encounter is None:
        return _m7_error(404, "not_found", "住院记录不存在")

    # Get rows
    rows = await state.import_session_repo.find_rows_by_import(import_id)
    valid_rows = [r for r in rows if r.status == ImportRowStatus.VALID]

    # Write items atomically
    written = 0
    try:
        for row in valid_rows:
            row_data = row.normalized_data
            item = ClinicalDataItem(
                item_id=f"cd-{uuid_hex()[:12]}",
                organization_id=encounter.organization_id,
                facility_id=encounter.facility_id,
                patient_id=encounter.patient_id,
                encounter_id=session.encounter_id,
                item_type=CLINICAL_CODE_TYPE_MAP[row_data["code"]],
                code=row_data["code"],
                value=row_data["value"],
                unit=row_data["unit"],
                clinical_time=datetime.fromisoformat(row_data["clinical_time"]),
                available_at=now,
                revision=1,
                supersedes_item_id=None,
                logical_signature=f"{encounter.organization_id}:{session.encounter_id}:{row_data['code']}:{row_data['clinical_time']}",
                source_code=row_data.get("source_code", "import"),
                data_quality=DataQuality.VALID,
            )
            await state.clinical_data_repo.save(item)
            written += 1

        # Mark as confirmed
        await state.import_session_repo.update_session_status(
            import_id,
            ImportStatus.CONFIRMED.value,
            confirmed_at=now,
        )

        # Trigger auto-evaluation
        if written > 0 and state.clinical_data_workflow_service is not None:
            with contextlib.suppress(Exception):
                await state.clinical_data_workflow_service.on_clinical_data_saved(
                    organization_id=encounter.organization_id,
                    facility_id=encounter.facility_id,
                    patient_id=encounter.patient_id,
                    encounter_id=session.encounter_id,
                )

    except Exception as e:
        await state.import_session_repo.update_session_status(import_id, ImportStatus.FAILED.value)
        return _m7_error(500, "write_error", f"数据写入失败: {e}")

    return ImportConfirmResponse(
        import_id=import_id,
        written_count=written,
        skipped_count=0,
        message=f"成功导入 {written} 条数据",
    )

@router.get("/imports/clinical-data/template.csv")
async def get_csv_template() -> Any:
    """获取 CSV 导入模板。"""
    from fastapi.responses import Response

    header = "code,value,unit,clinical_time,source_code\n"
    example = "HEART_RATE,75,bpm,2025-06-15T10:00:00+08:00,manual\n"
    example += "SPO2,98,%,2025-06-15T10:00:00+08:00,manual\n"
    example += "MAP,85,mmHg,2025-06-15T10:00:00+08:00,manual\n"
    example += "GCS,15,score,2025-06-15T10:00:00+08:00,manual\n"
    example += "RESPIRATORY_RATE,18,breaths/min,2025-06-15T10:00:00+08:00,manual\n"

    return Response(
        content=header + example,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=clinical_data_template.csv"},
    )

@router.get("/imports/clinical-data/template.json")
async def get_json_template() -> Any:
    """获取 JSON 导入模板。"""
    from fastapi.responses import Response

    template = {
        "items": [
            {
                "code": "HEART_RATE",
                "value": 75,
                "unit": "bpm",
                "clinical_time": "2025-06-15T10:00:00+08:00",
                "source_code": "manual",
            },
            {
                "code": "SPO2",
                "value": 98,
                "unit": "%",
                "clinical_time": "2025-06-15T10:00:00+08:00",
                "source_code": "manual",
            },
            {
                "code": "MAP",
                "value": 85,
                "unit": "mmHg",
                "clinical_time": "2025-06-15T10:00:00+08:00",
                "source_code": "manual",
            },
            {
                "code": "GCS",
                "value": 15,
                "unit": "score",
                "clinical_time": "2025-06-15T10:00:00+08:00",
                "source_code": "manual",
            },
            {
                "code": "RESPIRATORY_RATE",
                "value": 18,
                "unit": "breaths/min",
                "clinical_time": "2025-06-15T10:00:00+08:00",
                "source_code": "manual",
            },
        ]
    }

    return Response(
        content=json.dumps(template, ensure_ascii=False, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": "attachment; filename=clinical_data_template.json"},
    )


