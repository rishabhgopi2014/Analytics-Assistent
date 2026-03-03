"""
Query execution orchestrator.
Handles the full flow: execute SQL → apply PII masking → format results.
"""

import logging
import time
from typing import Optional

from backend.db_client import execute_query, QueryResult
from backend.pii_masking import mask_pii_in_results, check_pii_in_columns
from backend.personas import PersonaType, get_persona

logger = logging.getLogger("banking-analytics.executor")


def execute_and_format(
    sql: str,
    persona_type: PersonaType,
    max_rows: int = 100,
) -> dict:
    """
    Execute a SQL query and return formatted, role-appropriate results.

    Args:
        sql: The SQL query to execute.
        persona_type: The user's persona (affects PII masking).
        max_rows: Maximum rows to return.

    Returns:
        Dict with execution results, metadata, and any governance info.
    """
    start = time.time()

    # Execute the query
    result: QueryResult = execute_query(sql, max_rows=max_rows)
    elapsed_ms = int((time.time() - start) * 1000)

    if result.error:
        return {
            "success": False,
            "error": result.error,
            "execution_time_ms": elapsed_ms,
        }

    persona = get_persona(persona_type)

    # For SELECT queries — return result data
    if result.query_type == "SELECT":
        # Check for PII columns
        pii_columns = check_pii_in_columns(result.columns)

        # Apply PII masking for Executive persona
        should_mask = not persona.can_access_pii and len(pii_columns) > 0
        rows = mask_pii_in_results(
            result.columns,
            result.rows,
            mask=should_mask,
        )

        governance = {}
        if should_mask:
            governance = {
                "pii_detected": True,
                "masked_columns": pii_columns,
                "message": f"PII columns ({', '.join(pii_columns)}) have been masked for the {persona.display_name} role.",
            }
        elif pii_columns:
            governance = {
                "pii_detected": True,
                "masked_columns": [],
                "message": f"PII columns present — visible to {persona.display_name} role.",
            }

        return {
            "success": True,
            "columns": result.columns,
            "rows": rows,
            "row_count": result.row_count,
            "query_type": result.query_type,
            "execution_time_ms": elapsed_ms,
            "governance": governance if governance else None,
        }

    # For DML/DDL queries — return affected rows
    return {
        "success": True,
        "columns": [],
        "rows": [],
        "row_count": 0,
        "query_type": result.query_type,
        "affected_rows": result.affected_rows,
        "execution_time_ms": elapsed_ms,
        "message": _format_dml_message(result.query_type, result.affected_rows),
    }


def _format_dml_message(query_type: str, affected_rows: Optional[int]) -> str:
    """Create a human-readable message for DML/DDL operations."""
    if affected_rows is not None:
        if query_type == "INSERT":
            return f"Successfully inserted {affected_rows} row(s)."
        elif query_type == "UPDATE":
            return f"Successfully updated {affected_rows} row(s)."
        elif query_type == "DELETE":
            return f"Successfully deleted {affected_rows} row(s)."

    if query_type == "CREATE":
        return "Object created successfully."
    elif query_type == "ALTER":
        return "Object altered successfully."
    elif query_type == "DROP":
        return "Object dropped successfully."

    return f"{query_type} operation completed successfully."
