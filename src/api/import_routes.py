"""Batch Import Routes for Rx-Isolate

批量导入 HIS 医嘱日志功能
"""
import logging
import json
import csv
from io import StringIO
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, UploadFile, File, Query
from pydantic import BaseModel

logger = logging.getLogger(__name__)
router = APIRouter()

LOG_DIR = Path("data")
LOG_FILE = LOG_DIR / "audit_log.jsonl"


class ImportResult(BaseModel):
    """导入结果模型"""
    imported: int = 0
    updated: int = 0
    skipped: int = 0
    errors: list[str] = []


@router.post("/audit-log", response_model=ImportResult)
async def import_audit_log(file: UploadFile = File(...)):
    """
    批量导入 JSONL 格式审计日志
    POST /import/audit-log
    """
    result = ImportResult()

    try:
        content = await file.read()
        lines = content.decode("utf-8").strip().split("\n")

        for i, line in enumerate(lines):
            line = line.strip()
            if not line:
                continue

            try:
                entry = json.loads(line)
                # Basic validation
                if not entry.get("prescription_id"):
                    result.errors.append(f"Line {i+1}: missing prescription_id")
                    continue

                # Check if exists (simple duplicate check by prescription_id + timestamp)
                exists = False
                if LOG_FILE.exists():
                    with open(LOG_FILE, "r", encoding="utf-8") as f:
                        for existing in f:
                            existing = existing.strip()
                            if not existing:
                                continue
                            try:
                                ex = json.loads(existing)
                                if ex.get("prescription_id") == entry.get("prescription_id"):
                                    if ex.get("timestamp") == entry.get("timestamp"):
                                        exists = True
                                        break
                            except json.JSONDecodeError:
                                continue

                if exists:
                    result.skipped += 1
                else:
                    with open(LOG_FILE, "a", encoding="utf-8") as f:
                        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
                    result.imported += 1

            except json.JSONDecodeError as e:
                result.errors.append(f"Line {i+1}: invalid JSON - {str(e)}")

        logger.info(f"Import audit-log: imported={result.imported}, updated={result.updated}, skipped={result.skipped}")
        return result

    except Exception as e:
        logger.error(f"Import audit-log failed: {e}")
        raise HTTPException(status_code=500, detail=f"Import failed: {str(e)}")


@router.post("/prescriptions", response_model=ImportResult)
async def import_prescriptions(file: UploadFile = File(...)):
    """
    批量导入 HIS 医嘱日志（支持 JSONL 和 CSV）
    POST /import/prescriptions
    """
    result = ImportResult()

    try:
        content = await file.read()
        filename = file.filename or ""

        if filename.endswith(".jsonl") or filename.endswith(".json"):
            # JSONL format
            lines = content.decode("utf-8").strip().split("\n")
            result = _import_jsonl_prescriptions(lines)

        elif filename.endswith(".csv"):
            # CSV format - convert to JSONL and import
            csv_content = content.decode("utf-8-sig")  # Handle BOM
            lines = _csv_to_jsonl(csv_content)
            result = _import_jsonl_prescriptions(lines)

        else:
            raise HTTPException(status_code=400, detail="Unsupported file format. Use .jsonl, .json, or .csv")

        logger.info(f"Import prescriptions: imported={result.imported}, updated={result.updated}, skipped={result.skipped}")
        return result

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Import prescriptions failed: {e}")
        raise HTTPException(status_code=500, detail=f"Import failed: {str(e)}")


def _csv_to_jsonl(csv_content: str) -> list[str]:
    """Convert CSV to JSONL lines"""
    lines = []
    reader = csv.DictReader(StringIO(csv_content))

    for row in reader:
        # Map CSV fields to audit log format
        entry = {
            "prescription_id": row.get("prescription_id", ""),
            "doctor_id": row.get("doctor_id", ""),
            "department": row.get("department", ""),
            "patient_id": row.get("patient_id", ""),
            "timestamp": row.get("timestamp", ""),
            "session_id": row.get("session_id", ""),
            "ai_suggestion": {
                "drug_name": row.get("drug_name", ""),
                "dosage": row.get("dosage", ""),
                "route": row.get("route", ""),
                "frequency": row.get("frequency", ""),
                "severity": row.get("severity", "low"),
            },
            "doctor_action": row.get("doctor_action", "confirm"),
        }

        lines.append(json.dumps(entry, ensure_ascii=False))

    return lines


def _import_jsonl_prescriptions(lines: list[str]) -> ImportResult:
    """Import prescriptions from JSONL lines"""
    result = ImportResult()

    for i, line in enumerate(lines):
        line = line.strip()
        if not line:
            continue

        try:
            entry = json.loads(line)
            if not entry.get("prescription_id"):
                result.errors.append(f"Line {i+1}: missing prescription_id")
                continue

            # Write to audit log
            LOG_DIR.mkdir(parents=True, exist_ok=True)
            with open(LOG_FILE, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
            result.imported += 1

        except json.JSONDecodeError as e:
            result.errors.append(f"Line {i+1}: invalid JSON - {str(e)}")

    return result