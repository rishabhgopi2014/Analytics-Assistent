"""
Audit logging module for compliance and governance.
Logs all queries to both file and database (when available).
"""

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from backend.config import settings

# Setup file logger
audit_logger = logging.getLogger("audit")
audit_logger.setLevel(logging.INFO)

# Create log directory if needed
log_dir = Path(__file__).resolve().parent.parent / "logs"
log_dir.mkdir(exist_ok=True)

file_handler = logging.FileHandler(log_dir / settings.AUDIT_LOG_FILE)
file_handler.setFormatter(
    logging.Formatter("%(asctime)s | %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
)
audit_logger.addHandler(file_handler)


class AuditEntry:
    """Represents a single audit log entry."""

    def __init__(
        self,
        user_persona: str,
        user_prompt: str,
        generated_query: Optional[str],
        query_type: Optional[str],
        tables_accessed: list[str],
        status: str,
        denial_reason: Optional[str] = None,
        chart_type: Optional[str] = None,
        execution_time_ms: Optional[int] = None,
        ip_address: Optional[str] = None,
    ):
        self.timestamp = datetime.now(timezone.utc).isoformat()
        self.user_persona = user_persona
        self.user_prompt = user_prompt
        self.generated_query = generated_query
        self.query_type = query_type
        self.tables_accessed = tables_accessed
        self.status = status
        self.denial_reason = denial_reason
        self.chart_type = chart_type
        self.execution_time_ms = execution_time_ms
        self.ip_address = ip_address

    def to_dict(self) -> dict:
        return {
            "timestamp": self.timestamp,
            "user_persona": self.user_persona,
            "user_prompt": self.user_prompt,
            "generated_query": self.generated_query,
            "query_type": self.query_type,
            "tables_accessed": self.tables_accessed,
            "status": self.status,
            "denial_reason": self.denial_reason,
            "chart_type": self.chart_type,
            "execution_time_ms": self.execution_time_ms,
            "ip_address": self.ip_address,
        }


# In-memory audit store (for demo / when DB is unavailable)
_audit_store: list[dict] = []


def log_audit(entry: AuditEntry) -> None:
    """Log an audit entry to file and in-memory store."""
    entry_dict = entry.to_dict()

    # File log
    audit_logger.info(json.dumps(entry_dict, default=str))

    # In-memory store (most recent 1000 entries)
    _audit_store.append(entry_dict)
    if len(_audit_store) > 1000:
        _audit_store.pop(0)


def get_audit_logs(limit: int = 50) -> list[dict]:
    """Retrieve recent audit logs from in-memory store."""
    return list(reversed(_audit_store[-limit:]))


def get_audit_stats() -> dict:
    """Get aggregate stats from audit logs."""
    if not _audit_store:
        return {
            "total_queries": 0,
            "by_persona": {},
            "by_status": {},
            "by_query_type": {},
        }

    total = len(_audit_store)
    by_persona = {}
    by_status = {}
    by_query_type = {}

    for entry in _audit_store:
        p = entry["user_persona"]
        s = entry["status"]
        q = entry.get("query_type", "Unknown")

        by_persona[p] = by_persona.get(p, 0) + 1
        by_status[s] = by_status.get(s, 0) + 1
        by_query_type[q] = by_query_type.get(q, 0) + 1

    return {
        "total_queries": total,
        "by_persona": by_persona,
        "by_status": by_status,
        "by_query_type": by_query_type,
    }
