"""Export Routes for Rx-Isolate

导出合规举证材料功能
"""
import logging
import json
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse

logger = logging.getLogger(__name__)
router = APIRouter()

LOG_DIR = Path("data")
LOG_FILE = LOG_DIR / "audit_log.jsonl"


def _get_audit_log_entries():
    """Get all audit log entries"""
    entries = []
    if LOG_FILE.exists():
        with open(LOG_FILE, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    entries.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return entries


@router.get("/audit-report")
async def export_audit_report():
    """
    导出完整审计报告 JSON
    GET /export/audit-report
    """
    entries = _get_audit_log_entries()

    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    filename = f"audit_report_{timestamp}.json"

    report = {
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "total_records": len(entries),
        "records": entries
    }

    logger.info(f"Export audit report: {len(entries)} records")

    return JSONResponse(
        content=report,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"'
        }
    )


@router.get("/suspicious-cases")
async def export_suspicious_cases(
    threshold: Optional[float] = Query(None, description="时间差阈值（秒）")
):
    """
    导出可疑案例列表 JSON
    GET /export/suspicious-cases
    """
    entries = _get_audit_log_entries()

    # Group by session_id
    session_entries = {}
    for entry in entries:
        sid = entry.get("session_id", "")
        if sid:
            if sid not in session_entries:
                session_entries[sid] = []
            session_entries[sid].append(entry)

    suspicious_cases = []
    threshold_seconds = threshold or 3.0

    for session_id, sess_entries in session_entries.items():
        if len(sess_entries) < 2:
            continue

        # Sort by timestamp
        sess_entries.sort(key=lambda x: x.get("timestamp", ""))

        first_ts = sess_entries[0].get("timestamp", "")
        for i in range(1, len(sess_entries)):
            entry = sess_entries[i]
            ts = entry.get("timestamp", "")

            # Simple time diff calculation (for JSON export)
            try:
                from datetime import datetime
                t1 = datetime.fromisoformat(first_ts.replace("Z", "+00:00"))
                t2 = datetime.fromisoformat(ts.replace("Z", "+00:00"))
                diff = (t2 - t1).total_seconds()
            except Exception:
                diff = 0

            if diff < threshold_seconds:
                suspicious_cases.append({
                    "prescription_id": entry.get("prescription_id"),
                    "session_id": session_id,
                    "time_diff_seconds": diff,
                    "severity": "high" if diff < 1 else "medium",
                    "ai_timestamp": first_ts,
                    "action_timestamp": ts,
                    "doctor_action": entry.get("doctor_action"),
                })

    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    filename = f"suspicious_cases_{timestamp}.json"

    result = {
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "threshold_seconds": threshold_seconds,
        "total_suspicious": len(suspicious_cases),
        "cases": suspicious_cases
    }

    logger.info(f"Export suspicious cases: {len(suspicious_cases)} cases")

    return JSONResponse(
        content=result,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"'
        }
    )


@router.get("/adoption-report")
async def export_adoption_report(
    start_date: Optional[str] = Query(None, description="开始日期 YYYY-MM-DD"),
    end_date: Optional[str] = Query(None, description="结束日期 YYYY-MM-DD")
):
    """
    导出采纳率报告 JSON
    GET /export/adoption-report
    """
    entries = _get_audit_log_entries()

    # Filter by date if provided
    if start_date or end_date:
        filtered = []
        for entry in entries:
            ts = entry.get("timestamp", "")
            if start_date and ts < start_date:
                continue
            if end_date and ts > end_date:
                continue
            filtered.append(entry)
        entries = filtered

    total = len(entries)
    confirmed = sum(1 for e in entries if e.get("doctor_action") == "confirm")
    modified = sum(1 for e in entries if e.get("doctor_action") == "modify")

    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    filename = f"adoption_report_{timestamp}.json"

    result = {
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "start_date": start_date,
        "end_date": end_date,
        "total_records": total,
        "confirmed": confirmed,
        "modified": modified,
        "adoption_rate": round(confirmed / total * 100, 2) if total > 0 else 0
    }

    logger.info(f"Export adoption report: total={total}, confirmed={confirmed}, modified={modified}")

    return JSONResponse(
        content=result,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"'
        }
    )