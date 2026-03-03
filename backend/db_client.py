"""
PostgreSQL database client module.
Handles connection pooling and query execution against the banking database.
Uses psycopg3 for modern async/sync PostgreSQL operations.
"""

import logging
from contextlib import contextmanager
from typing import Optional

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from backend.config import settings

logger = logging.getLogger("banking-analytics.db")

# ── Connection Pool ──────────────────────────────────────────────────

_pool: Optional[ConnectionPool] = None


def get_connection_pool() -> Optional[ConnectionPool]:
    """Get or create the connection pool (lazy initialization)."""
    global _pool
    if _pool is not None:
        return _pool

    try:
        _pool = ConnectionPool(
            conninfo=settings.database_url,
            min_size=1,
            max_size=5,
            open=True,
            kwargs={"row_factory": dict_row},
        )
        logger.info("PostgreSQL connection pool created successfully.")
        return _pool
    except Exception as e:
        logger.warning(f"Could not create PostgreSQL pool: {e}")
        return None


def close_pool() -> None:
    """Close the connection pool."""
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None
        logger.info("PostgreSQL connection pool closed.")


# ── Query Execution ─────────────────────────────────────────────────

class QueryResult:
    """Structured result from a database query."""

    def __init__(
        self,
        columns: list[str],
        rows: list[dict],
        row_count: int,
        query_type: str,
        affected_rows: Optional[int] = None,
        error: Optional[str] = None,
    ):
        self.columns = columns
        self.rows = rows
        self.row_count = row_count
        self.query_type = query_type
        self.affected_rows = affected_rows
        self.error = error

    def to_dict(self) -> dict:
        return {
            "columns": self.columns,
            "rows": self.rows,
            "row_count": self.row_count,
            "query_type": self.query_type,
            "affected_rows": self.affected_rows,
            "error": self.error,
        }


def execute_query(sql: str, max_rows: int = 100) -> QueryResult:
    """
    Execute a SQL query against the PostgreSQL database.
    Returns a QueryResult with columns, rows, and metadata.

    Args:
        sql: The SQL query to execute.
        max_rows: Maximum number of rows to return (default 100, safety limit).

    Returns:
        QueryResult with the execution results.
    """
    pool = get_connection_pool()
    if pool is None:
        return QueryResult(
            columns=[],
            rows=[],
            row_count=0,
            query_type="UNKNOWN",
            error="Database not connected. Please check PostgreSQL configuration.",
        )

    sql_upper = sql.strip().upper()
    query_type = "UNKNOWN"
    for kw in ["SELECT", "INSERT", "UPDATE", "DELETE", "CREATE", "ALTER", "DROP"]:
        if sql_upper.startswith(kw):
            query_type = kw
            break

    try:
        with pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql)

                if query_type == "SELECT":
                    # Fetch results for SELECT queries
                    columns = [desc.name for desc in cur.description] if cur.description else []
                    rows = cur.fetchmany(max_rows)
                    row_count = len(rows)

                    # Convert any non-serializable types
                    clean_rows = []
                    for row in rows:
                        clean_row = {}
                        for k, v in row.items():
                            clean_row[k] = _serialize_value(v)
                        clean_rows.append(clean_row)

                    return QueryResult(
                        columns=columns,
                        rows=clean_rows,
                        row_count=row_count,
                        query_type=query_type,
                    )
                else:
                    # DML/DDL queries
                    conn.commit()
                    affected = cur.rowcount if cur.rowcount >= 0 else None
                    return QueryResult(
                        columns=[],
                        rows=[],
                        row_count=0,
                        query_type=query_type,
                        affected_rows=affected,
                    )

    except psycopg.errors.InsufficientPrivilege as e:
        logger.warning(f"Permission denied: {e}")
        return QueryResult(
            columns=[], rows=[], row_count=0, query_type=query_type,
            error=f"Permission denied: {str(e)}"
        )
    except psycopg.errors.SyntaxError as e:
        logger.warning(f"SQL syntax error: {e}")
        return QueryResult(
            columns=[], rows=[], row_count=0, query_type=query_type,
            error=f"SQL syntax error: {str(e)}"
        )
    except psycopg.errors.UndefinedTable as e:
        logger.warning(f"Table not found: {e}")
        return QueryResult(
            columns=[], rows=[], row_count=0, query_type=query_type,
            error=f"Table not found: {str(e)}"
        )
    except psycopg.errors.UndefinedColumn as e:
        logger.warning(f"Column not found: {e}")
        return QueryResult(
            columns=[], rows=[], row_count=0, query_type=query_type,
            error=f"Column not found: {str(e)}"
        )
    except Exception as e:
        logger.error(f"Database error: {e}")
        return QueryResult(
            columns=[], rows=[], row_count=0, query_type=query_type,
            error=f"Database error: {str(e)}"
        )


def test_connection() -> dict:
    """Test the database connection and return status info."""
    pool = get_connection_pool()
    if pool is None:
        return {
            "connected": False,
            "error": "Could not create connection pool.",
        }

    try:
        with pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT version()")
                row = cur.fetchone()
                version = row["version"] if row else "Unknown"

                cur.execute("""
                    SELECT table_name
                    FROM information_schema.tables
                    WHERE table_schema = 'public'
                    ORDER BY table_name
                """)
                tables = [r["table_name"] for r in cur.fetchall()]

                return {
                    "connected": True,
                    "version": version,
                    "database": settings.POSTGRES_DB,
                    "tables": tables,
                    "table_count": len(tables),
                }
    except Exception as e:
        return {
            "connected": False,
            "error": str(e),
        }


def _serialize_value(val):
    """Convert non-JSON-serializable values to strings."""
    if val is None:
        return None
    if isinstance(val, (str, int, float, bool)):
        return val
    # Handle Decimal, datetime, date, etc.
    from decimal import Decimal
    from datetime import datetime, date, time
    if isinstance(val, Decimal):
        return float(val)
    if isinstance(val, (datetime, date, time)):
        return val.isoformat()
    return str(val)
