"""
Audit API Routes
处方AI「隔离舱」审计日志相关 API 路由
"""
import asyncio
import json
import logging
import os
import uuid
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, field_validator

logger = logging.getLogger(__name__)
router = APIRouter()

# Suspicious case threshold (seconds) - configurable via environment
SUSPICIOUS_THRESHOLD_SECONDS = float(os.getenv("SUSPICIOUS_THRESHOLD_SECONDS", "3"))

# Thread-safe lock for concurrent JSONL writes
_write_lock = asyncio.Lock()

# JSONL log file path (from environment or default)
LOG_DIR = Path(os.getenv("LOG_DIR", "data"))
LOG_FILE = LOG_DIR / "audit_log.jsonl"


class ModificationDetailRequest(BaseModel):
    """修改详情请求模型"""
    original_drug: str = Field(default="", description="原始药品名称")
    modified_drug: str = Field(default="", description="修改后药品名称")
    original_dosage: str = Field(default="", description="原始剂量")
    modified_dosage: str = Field(default="", description="修改后剂量")
    original_route: str = Field(default="", description="原始给药途径")
    modified_route: str = Field(default="", description="修改后途径")
    original_frequency: str = Field(default="", description="原始频率")
    modified_frequency: str = Field(default="", description="修改后频率")


class AIReportRequest(BaseModel):
    """AI建议请求模型"""
    drug_name: str = Field(default="", description="药品名称")
    dosage: str = Field(default="", description="剂量")
    route: str = Field(default="", description="给药途径")
    frequency: str = Field(default="", description="频率")
    severity: str = Field(default="low", description="严重度: high/medium/low")


class AuditPrescriptionRequest(BaseModel):
    """处方审计请求模型"""
    action: str
    prescription_id: str
    session_id: str
    doctor_id: str
    timestamp: str
    patient_id: str | None = None
    ai_suggestion: AIReportRequest | dict
    modification_detail: ModificationDetailRequest | dict | None = None
    summary: str | None = Field(default=None, description="LLM 生成的差异摘要")

    @field_validator("action")
    @classmethod
    def validate_action(cls, v: str) -> str:
        if v not in ("confirm", "modify"):
            raise ValueError(f"action must be 'confirm' or 'modify', got '{v}'")
        return v


def _normalize_ai_suggestion(data: AIReportRequest | dict) -> dict:
    """Normalize ai_suggestion to dict"""
    if isinstance(data, AIReportRequest):
        return data.model_dump()
    return data


def _normalize_modification_detail(data: ModificationDetailRequest | dict | None) -> dict | None:
    """Normalize modification_detail to dict or None"""
    if data is None:
        return None
    if isinstance(data, ModificationDetailRequest):
        return data.model_dump()
    return data


@router.post("/prescription")
async def audit_prescription(request: AuditPrescriptionRequest):
    """
    接收前端操作日志并写入审计日志
    POST /audit/prescription
    """
    log_id = str(uuid.uuid4())[:8]
    logger.info(
        f"[{log_id}] Audit request: action={request.action}, "
        f"prescription_id={request.prescription_id}, doctor_id={request.doctor_id}"
    )

    # Normalize ai_suggestion
    ai_suggestion_data = _normalize_ai_suggestion(request.ai_suggestion)

    # Normalize modification_detail
    modification_detail_data = _normalize_modification_detail(request.modification_detail)

    # Build log entry dict
    log_entry = {
        "log_id": log_id,
        "prescription_id": request.prescription_id,
        "session_id": request.session_id,
        "doctor_id": request.doctor_id,
        "timestamp": request.timestamp,
        "patient_id": request.patient_id,
        "ai_suggestion": ai_suggestion_data,
        "doctor_action": request.action,
        "modification_detail": modification_detail_data,
        "summary": request.summary,
        "llm_summary_timestamp": datetime.utcnow().isoformat() + "Z" if request.summary else None,
    }

    # Ensure log directory exists
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    # Write to JSONL with lock for concurrent safety
    try:
        async with _write_lock:
            with open(LOG_FILE, "a", encoding="utf-8") as f:
                f.write(json.dumps(log_entry, ensure_ascii=False) + "\n")
        logger.info(f"[{log_id}] Audit log written successfully")
        return {"status": "logged", "log_id": log_id}
    except Exception as e:
        logger.error(f"[{log_id}] Failed to write audit log: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to write audit log: {str(e)}")


@router.get("/prescription/{prescription_id}")
async def get_prescription_audit(
    prescription_id: str,
    start_time: str | None = None,
    end_time: str | None = None,
    page: int = 1,
    page_size: int = 20,
):
    """
    查询单条审计记录
    GET /audit/prescription/<prescription_id>
    """
    if page < 1:
        page = 1
    if page_size < 1:
        page_size = 20
    if page_size > 100:
        page_size = 100

    results = []
    try:
        if not LOG_FILE.exists():
            raise HTTPException(status_code=404, detail="Prescription not found")

        with open(LOG_FILE, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if entry.get("prescription_id") != prescription_id:
                    continue

                # Filter by time range if provided
                if start_time:
                    if entry.get("timestamp", "") < start_time:
                        continue
                if end_time:
                    if entry.get("timestamp", "") > end_time:
                        continue

                results.append(entry)

        if not results:
            raise HTTPException(status_code=404, detail="Prescription not found")

        # Sort by timestamp descending (most recent first)
        results.sort(key=lambda x: x.get("timestamp", ""), reverse=True)

        # Pagination
        total = len(results)
        start_idx = (page - 1) * page_size
        end_idx = start_idx + page_size
        paginated = results[start_idx:end_idx]

        logger.info(
            f"Query prescription audit: prescription_id={prescription_id}, "
            f"total={total}, page={page}, page_size={page_size}"
        )

        return {
            "prescription_id": prescription_id,
            "total": total,
            "page": page,
            "page_size": page_size,
            "data": paginated,
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to query audit log: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to query audit log: {str(e)}")


def _parse_timestamp(ts: str) -> datetime | None:
    """Parse timestamp string to datetime object. Supports multiple formats."""
    if not ts:
        return None
    formats = [
        "%Y-%m-%dT%H:%M:%S.%fZ",
        "%Y-%m-%dT%H:%M:%SZ",
        "%Y-%m-%dT%H:%M:%S.%f",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M:%S.%f",
        "%Y-%m-%d %H:%M:%S",
    ]
    for fmt in formats:
        try:
            return datetime.strptime(ts, fmt)
        except ValueError:
            continue
    # Try parsing without timezone info
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except Exception:
        return None


@router.get("/timeline/{session_id}")
async def get_session_timeline(session_id: str):
    """
    获取同一 session 的所有操作时间线
    GET /audit/timeline/<session_id>
    返回该 session 内 AI 建议 → 医师操作的时间差
    """
    timeline = []
    try:
        if not LOG_FILE.exists():
            return {"session_id": session_id, "timeline": [], "total": 0}

        with open(LOG_FILE, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if entry.get("session_id") != session_id:
                    continue
                timeline.append(entry)

        if not timeline:
            raise HTTPException(status_code=404, detail="Session not found")

        # Sort by timestamp ascending
        timeline.sort(key=lambda x: x.get("timestamp", ""))

        # Calculate time differences between consecutive entries
        result = []
        prev_ts = None
        prev_dt = None
        for entry in timeline:
            ts = entry.get("timestamp", "")
            dt = _parse_timestamp(ts)
            entry["_parsed_timestamp"] = ts
            entry["_time_diff_seconds"] = None
            entry["_is_suspicious"] = False

            if prev_dt and dt:
                diff = (dt - prev_dt).total_seconds()
                entry["_time_diff_seconds"] = diff
                if diff < SUSPICIOUS_THRESHOLD_SECONDS:
                    entry["_is_suspicious"] = True
                    entry["_severity"] = "high" if diff < 1 else "medium"

            result.append(entry)
            prev_ts = ts
            prev_dt = dt

        logger.info(
            f"Query session timeline: session_id={session_id}, entries={len(result)}"
        )

        return {
            "session_id": session_id,
            "timeline": result,
            "total": len(result),
            "threshold_seconds": SUSPICIOUS_THRESHOLD_SECONDS,
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to query session timeline: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to query session timeline: {str(e)}")


@router.get("/suspicious")
async def get_suspicious_cases():
    """
    获取所有疑似跳过复核的可疑案例（时间差 < 阈值）
    GET /audit/suspicious
    """
    suspicious_cases = []
    try:
        if not LOG_FILE.exists():
            return {"suspicious_cases": [], "total": 0, "threshold_seconds": SUSPICIOUS_THRESHOLD_SECONDS}

        # Group by session_id and calculate time differences
        session_entries: dict[str, list] = {}
        with open(LOG_FILE, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                except json.JSONDecodeError:
                    continue
                sid = entry.get("session_id", "")
                if sid:
                    if sid not in session_entries:
                        session_entries[sid] = []
                    session_entries[sid].append(entry)

        # Process each session
        for session_id, entries in session_entries.items():
            if len(entries) < 2:
                continue

            # Sort by timestamp ascending
            entries.sort(key=lambda x: x.get("timestamp", ""))

            # The first entry is when AI suggestion was shown to doctor
            # Subsequent entries are doctor actions to evaluate
            first_ts = entries[0].get("timestamp", "")
            first_dt = _parse_timestamp(first_ts)
            if not first_dt:
                continue

            # Check subsequent entries (skip first entry - it's the AI suggestion itself)
            for i in range(1, len(entries)):
                entry = entries[i]
                action = entry.get("doctor_action", "")
                ts = entry.get("timestamp", "")
                dt = _parse_timestamp(ts)

                if not dt:
                    continue

                # Calculate time diff from first entry (AI suggestion shown) to this action
                diff = (dt - first_dt).total_seconds()
                if diff < SUSPICIOUS_THRESHOLD_SECONDS:
                    suspicious_cases.append({
                        "prescription_id": entry.get("prescription_id"),
                        "session_id": session_id,
                        "time_diff_seconds": diff,
                        "severity": "high" if diff < 1 else "medium",
                        "ai_timestamp": first_ts,
                        "action_timestamp": ts,
                        "doctor_action": action,
                    })
                    break  # Only flag the first action after AI suggestion

        suspicious_cases.sort(key=lambda x: x.get("time_diff_seconds", 0))

        logger.info(
            f"Query suspicious cases: total={len(suspicious_cases)}, "
            f"threshold={SUSPICIOUS_THRESHOLD_SECONDS}s"
        )

        return {
            "suspicious_cases": suspicious_cases,
            "total": len(suspicious_cases),
            "threshold_seconds": SUSPICIOUS_THRESHOLD_SECONDS,
        }
    except Exception as e:
        logger.error(f"Failed to query suspicious cases: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to query suspicious cases: {str(e)}")