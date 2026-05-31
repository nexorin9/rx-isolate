"""
Stats Module - 采纳率统计引擎
从 JSONL 审计日志中聚合 AI 采纳率数据
"""
import json
import logging
import os
import sqlite3
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

from src.models.schemas import AIReport

logger = logging.getLogger(__name__)

# Database path from environment or default
DB_PATH = os.getenv("DB_PATH", "data/audit.db")

# JSONL log file path
LOG_DIR = Path(os.getenv("LOG_DIR", "data"))
LOG_FILE = LOG_DIR / "audit_log.jsonl"

# Stats cache (simple in-memory cache)
_stats_cache: dict = {}
_cache_ttl: float = 60  # seconds
_last_cache_time: float = 0


def _get_db_path() -> Path:
    """Get database path and ensure directory exists"""
    db_path = Path(DB_PATH)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    return db_path


def init_database() -> sqlite3.Connection:
    """Initialize SQLite database with audit_logs table"""
    conn = sqlite3.connect(_get_db_path())
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            log_id TEXT,
            prescription_id TEXT NOT NULL,
            session_id TEXT NOT NULL,
            doctor_id TEXT NOT NULL,
            department TEXT,
            timestamp TEXT NOT NULL,
            patient_id TEXT,
            action TEXT NOT NULL,
            ai_suggestion_json TEXT,
            modification_detail_json TEXT,
            llm_summary TEXT,
            llm_summary_timestamp TEXT
        )
    """)

    # Create indexes for common queries
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_prescription_id ON audit_logs(prescription_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_session_id ON audit_logs(session_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_doctor_id ON audit_logs(doctor_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_timestamp ON audit_logs(timestamp)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_action ON audit_logs(action)")

    conn.commit()
    return conn


def import_jsonl_to_sqlite() -> int:
    """Import JSONL audit log entries to SQLite database"""
    if not LOG_FILE.exists():
        logger.warning(f"JSONL file not found: {LOG_FILE}")
        return 0

    conn = init_database()
    cursor = conn.cursor()
    imported_count = 0

    try:
        with open(LOG_FILE, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)

                    # Extract fields from JSONL entry
                    prescription_id = entry.get("prescription_id", "")
                    session_id = entry.get("session_id", "")
                    doctor_id = entry.get("doctor_id", "")
                    timestamp = entry.get("timestamp", "")
                    patient_id = entry.get("patient_id", "")
                    action = entry.get("doctor_action", entry.get("action", ""))
                    ai_suggestion_json = json.dumps(entry.get("ai_suggestion", {}), ensure_ascii=False)
                    modification_detail_json = json.dumps(entry.get("modification_detail", {}), ensure_ascii=False) if entry.get("modification_detail") else None
                    llm_summary = entry.get("llm_summary", "")
                    llm_summary_timestamp = entry.get("llm_summary_timestamp", "")

                    # Try to extract department from doctor_id or use default
                    # In real scenario, doctor_id might contain department info or we'd join with another table
                    department = None

                    cursor.execute("""
                        INSERT INTO audit_logs
                        (log_id, prescription_id, session_id, doctor_id, department,
                         timestamp, patient_id, action, ai_suggestion_json,
                         modification_detail_json, llm_summary, llm_summary_timestamp)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        entry.get("log_id", ""),
                        prescription_id,
                        session_id,
                        doctor_id,
                        department,
                        timestamp,
                        patient_id,
                        action,
                        ai_suggestion_json,
                        modification_detail_json,
                        llm_summary,
                        llm_summary_timestamp
                    ))
                    imported_count += 1
                except json.JSONDecodeError as e:
                    logger.warning(f"Failed to parse JSONL line: {e}")
                    continue
                except Exception as e:
                    logger.warning(f"Failed to import line: {e}")
                    continue

        conn.commit()
        logger.info(f"Imported {imported_count} entries from JSONL to SQLite")
        return imported_count
    finally:
        conn.close()


def _invalidate_cache():
    """Invalidate stats cache"""
    global _stats_cache, _last_cache_time
    _stats_cache = {}
    _last_cache_time = 0


def _get_cached(key: str) -> Optional[dict]:
    """Get value from cache if not expired"""
    global _stats_cache, _last_cache_time, _cache_ttl
    if key in _stats_cache:
        if time.time() - _last_cache_time < _cache_ttl:
            return _stats_cache[key]
    return None


def _set_cached(key: str, value: dict):
    """Set value in cache"""
    global _stats_cache, _last_cache_time
    _stats_cache[key] = value
    _last_cache_time = time.time()


def get_adoption_rate_sql() -> str:
    """Return the SQL query for overall adoption rate"""
    return """
        SELECT
            COUNT(*) as total,
            SUM(CASE WHEN action = 'confirm' THEN 1 ELSE 0 END) as confirmed
        FROM audit_logs
    """


def get_adoption_rate_by_department(start_date: str = None, end_date: str = None) -> list[dict]:
    """Get adoption rate grouped by department"""
    cache_key = f"adoption_by_department_{start_date}_{end_date}"
    cached = _get_cached(cache_key)
    if cached:
        return cached

    conn = init_database()
    cursor = conn.cursor()

    # Build date filter (timestamps use ISO format with T separator)
    date_filter = ""
    params = []
    if start_date:
        date_filter += " AND timestamp >= ?"
        params.append(start_date + "T00:00:00")
    if end_date:
        date_filter += " AND timestamp <= ?"
        params.append(end_date + "T23:59:59")

    # Since department is not populated in current schema, we'll use doctor_id prefix as workaround
    # In production, you'd join with a doctor/department table
    cursor.execute(f"""
        SELECT
            COALESCE(department, SUBSTR(doctor_id, 1, INSTR(doctor_id || '-', '-') - 1)) as department,
            COUNT(*) as total,
            SUM(CASE WHEN action = 'confirm' THEN 1 ELSE 0 END) as confirmed
        FROM audit_logs
        WHERE 1=1 {date_filter}
        GROUP BY department
        ORDER BY total DESC
    """, params)

    results = []
    for row in cursor.fetchall():
        dept, total, confirmed = row
        results.append({
            "department": dept or "Unknown",
            "total": total,
            "confirmed": confirmed,
            "adoption_rate": round(confirmed / total * 100, 2) if total > 0 else 0.0
        })

    conn.close()
    _set_cached(cache_key, results)
    return results


def get_adoption_rate_by_period(period: str = "day", start_date: str = None, end_date: str = None) -> list[dict]:
    """
    Get adoption rate grouped by time period.

    Args:
        period: 'day', 'week', or 'month'
        start_date: filter start date (YYYY-MM-DD)
        end_date: filter end date (YYYY-MM-DD)
    """
    cache_key = f"adoption_by_{period}_{start_date}_{end_date}"
    cached = _get_cached(cache_key)
    if cached:
        return cached

    conn = init_database()
    cursor = conn.cursor()

    # Build date filter (timestamps use ISO format with T separator)
    date_filter = ""
    params = []
    if start_date:
        date_filter += " timestamp >= ?"
        params.append(start_date + "T00:00:00")
    if end_date:
        if date_filter:
            date_filter += " AND "
        date_filter += " timestamp <= ?"
        params.append(end_date + "T23:59:59")

    where_clause = f"WHERE {date_filter}" if date_filter else ""

    # Determine date format based on period
    if period == "day":
        date_expr = "DATE(timestamp)"
    elif period == "week":
        date_expr = "strftime('%Y-W%W', timestamp)"
    elif period == "month":
        date_expr = "strftime('%Y-%m', timestamp)"
    else:
        date_expr = "DATE(timestamp)"

    cursor.execute(f"""
        SELECT
            {date_expr} as period,
            COUNT(*) as total,
            SUM(CASE WHEN action = 'confirm' THEN 1 ELSE 0 END) as confirmed
        FROM audit_logs
        {where_clause}
        GROUP BY {date_expr}
        ORDER BY period DESC
        LIMIT 100
    """, params)

    results = []
    for row in cursor.fetchall():
        period_val, total, confirmed = row
        results.append({
            "period": period_val,
            "total": total,
            "confirmed": confirmed,
            "adoption_rate": round(confirmed / total * 100, 2) if total > 0 else 0.0
        })

    conn.close()
    _set_cached(cache_key, results)
    return results


def get_adoption_rate_by_drug_type(start_date: str = None, end_date: str = None) -> list[dict]:
    """
    Get adoption rate grouped by drug type.
    Drug type is extracted from ai_suggestion_json -> drug_name -> categorize.
    """
    cache_key = f"adoption_by_drug_type_{start_date}_{end_date}"
    cached = _get_cached(cache_key)
    if cached:
        return cached

    conn = init_database()
    cursor = conn.cursor()

    # Build date filter (timestamps use ISO format with T separator)
    date_filter = ""
    params = []
    if start_date:
        date_filter += " timestamp >= ?"
        params.append(start_date + "T00:00:00")
    if end_date:
        if date_filter:
            date_filter += " AND "
        date_filter += " timestamp <= ?"
        params.append(end_date + "T23:59:59")

    where_clause = f"WHERE {date_filter}" if date_filter else "WHERE ai_suggestion_json IS NOT NULL"

    cursor.execute(f"""
        SELECT ai_suggestion_json, action
        FROM audit_logs
        {where_clause}
    """, params)

    drug_stats: dict = {}
    for row in cursor.fetchall():
        ai_suggestion_json, action = row
        if not ai_suggestion_json:
            continue
        try:
            suggestion = json.loads(ai_suggestion_json)
            drug_name = suggestion.get("drug_name", "")
            drug_type = _categorize_drug(drug_name)

            if drug_type not in drug_stats:
                drug_stats[drug_type] = {"total": 0, "confirmed": 0}

            drug_stats[drug_type]["total"] += 1
            if action == "confirm":
                drug_stats[drug_type]["confirmed"] += 1
        except json.JSONDecodeError:
            continue

    results = []
    for drug_type, stats in sorted(drug_stats.items(), key=lambda x: x[1]["total"], reverse=True):
        total = stats["total"]
        confirmed = stats["confirmed"]
        results.append({
            "drug_type": drug_type,
            "total": total,
            "confirmed": confirmed,
            "adoption_rate": round(confirmed / total * 100, 2) if total > 0 else 0.0
        })

    conn.close()
    _set_cached("adoption_by_drug_type", results)
    return results


def _categorize_drug(drug_name: str) -> str:
    """
    Categorize drug name into type.
    This is a simplified categorization - in production you'd use ATC classification.
    """
    if not drug_name:
        return "Other"

    drug_name_lower = drug_name.lower()

    # Antibiotics categories
    antibiotics = ["青霉素", "阿莫西林", "头孢", "霉素", "氟喹诺酮", "左氧氟沙星", "阿奇霉素", "克拉霉素"]
    for ab in antibiotics:
        if ab in drug_name_lower:
            return "Antibiotics"

    # Analgesics
    analgesics = ["布洛芬", "对乙酰氨基酚", "扑热息痛", "曲马多", "吗啡", "芬太尼"]
    for an in analgesics:
        if an in drug_name_lower:
            return "Analgesics"

    # Cardiovascular
    cv_drugs = ["硝苯地平", "氨氯地平", "贝那普利", "缬沙坦", "美托洛尔", "阿司匹林"]
    for cv in cv_drugs:
        if cv in drug_name_lower:
            return "Cardiovascular"

    # Antidiabetic
    dm_drugs = ["二甲双胍", "格列齐特", "胰岛素", "阿卡波糖"]
    for dm in dm_drugs:
        if dm in drug_name_lower:
            return "Antidiabetic"

    # Gastrointestinal
    gi_drugs = ["奥美拉唑", "兰索拉唑", "泮托拉唑", "蒙脱石"]
    for gi in gi_drugs:
        if gi in drug_name_lower:
            return "Gastrointestinal"

    # Antiviral
    antiviral = ["奥司他韦", "阿昔洛韦", "利巴韦林"]
    for av in antiviral:
        if av in drug_name_lower:
            return "Antiviral"

    return "Other"


def get_overall_stats(start_date: str = None, end_date: str = None) -> dict:
    """Get overall statistics"""
    cache_key = f"overall_stats_{start_date}_{end_date}"
    cached = _get_cached(cache_key)
    if cached:
        return cached

    conn = init_database()
    cursor = conn.cursor()

    # Build date filter (timestamps use ISO format with T separator)
    date_filter = ""
    params = []
    if start_date:
        date_filter += " timestamp >= ?"
        params.append(start_date + "T00:00:00")
    if end_date:
        if date_filter:
            date_filter += " AND "
        date_filter += " timestamp <= ?"
        params.append(end_date + "T23:59:59")

    where_clause = f"WHERE {date_filter}" if date_filter else ""

    cursor.execute(f"""
        SELECT
            COUNT(*) as total,
            SUM(CASE WHEN action = 'confirm' THEN 1 ELSE 0 END) as confirmed,
            SUM(CASE WHEN action = 'modify' THEN 1 ELSE 0 END) as modified
        FROM audit_logs
        {where_clause}
    """, params)

    row = cursor.fetchone()
    total = row[0] if row else 0
    confirmed = row[1] if row else 0
    modified = row[2] if row else 0

    conn.close()

    result = {
        "total": total,
        "confirmed": confirmed,
        "modified": modified,
        "adoption_rate": round(confirmed / total * 100, 2) if total > 0 else 0.0
    }

    _set_cached("overall_stats", result)
    return result


def get_suspicious_cases_list(threshold: float = 3.0) -> list[dict]:
    """
    Get list of suspicious cases where time diff < threshold.
    Returns prescription_id, session_id, time_diff_seconds, severity.
    """
    cache_key = f"suspicious_cases_{threshold}"
    cached = _get_cached(cache_key)
    if cached:
        return cached

    conn = init_database()
    cursor = conn.cursor()

    # This will be populated by the audit routes that read JSONL directly
    # For now return empty list - actual suspicious detection happens in routes.py
    # which has access to the full timeline
    conn.close()
    return []


if __name__ == "__main__":
    # Test the stats module
    print("Testing stats module...")

    # Initialize DB
    init_database()

    # Import JSONL if exists
    count = import_jsonl_to_sqlite()
    print(f"Imported {count} entries")

    # Get overall stats
    stats = get_overall_stats()
    print(f"Overall stats: {stats}")

    # Get by department
    by_dept = get_adoption_rate_by_department()
    print(f"By department: {by_dept}")

    # Get by period
    by_day = get_adoption_rate_by_period("day")
    print(f"By day: {by_day}")