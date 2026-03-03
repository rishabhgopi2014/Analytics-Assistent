"""
FastAPI application for Banking Analytics Assistant.
Provides REST API with authentication and role-based access.
"""

import logging
import secrets
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from typing import Optional

from backend.config import settings
from backend.personas import PersonaType, PERSONAS, get_persona, authenticate_persona
from backend.ollama_client import query_ollama
from backend.audit import get_audit_logs, get_audit_stats
from backend.db_client import test_connection, close_pool
from backend.query_executor import execute_and_format

# ── Logging ──────────────────────────────────────────────────────────

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("banking-analytics")


# ── Session Store (in-memory) ────────────────────────────────────────
# For production, use Redis or DB-backed sessions
active_sessions: dict[str, dict] = {}


def create_session(persona: str) -> str:
    """Create a new session token for an authenticated user."""
    token = secrets.token_urlsafe(32)
    active_sessions[token] = {
        "persona": persona,
    }
    return token


def get_session(token: str) -> Optional[dict]:
    """Look up a session by token."""
    return active_sessions.get(token)


def get_current_user(request: Request) -> dict:
    """Extract the authenticated user from the request Authorization header."""
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        token = auth[7:]
        session = get_session(token)
        if session:
            return session
    raise HTTPException(status_code=401, detail="Not authenticated")


# ── Lifespan (startup/shutdown) ──────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan — handles startup and shutdown events."""
    logger.info("Banking Analytics Assistant starting up...")
    db_status = test_connection()
    if db_status.get("connected"):
        logger.info(f"Database connected: {db_status.get('database')} ({db_status.get('table_count')} tables)")
    else:
        logger.warning(f"Database not available: {db_status.get('error', 'Unknown error')}")
        logger.info("The app will still work for SQL generation (without execution).")
    yield
    logger.info("Shutting down — closing database pool...")
    close_pool()


# ── FastAPI App ──────────────────────────────────────────────────────

app = FastAPI(
    title="Banking Analytics Assistant",
    description="Secure banking analytics with Mistral AI via Ollama",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static files
frontend_dir = Path(__file__).resolve().parent.parent / "frontend"
if frontend_dir.exists():
    app.mount("/static", StaticFiles(directory=str(frontend_dir)), name="static")


# ── Request / Response Models ────────────────────────────────────────

class LoginRequest(BaseModel):
    persona: str = Field(..., description="User persona: db_admin or executive")
    password: str = Field(..., description="Login password")


class QueryRequest(BaseModel):
    prompt: str = Field(..., min_length=3, max_length=2000, description="Natural language query")


class ExecuteRequest(BaseModel):
    sql: str = Field(..., min_length=3, description="SQL query to execute")


class QueryResponse(BaseModel):
    sql: Optional[str] = None
    chart_type: Optional[str] = None
    chart_title: Optional[str] = None
    explanation: Optional[str] = None
    query_type: Optional[str] = None
    tables_accessed: Optional[list[str]] = None
    execution_time_ms: Optional[int] = None
    status: str
    error: Optional[str] = None


# ── Public Routes ────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def root():
    """Serve the frontend (login page or dashboard)."""
    index_path = frontend_dir / "index.html"
    if index_path.exists():
        return FileResponse(str(index_path))
    return HTMLResponse("<h1>Banking Analytics Assistant</h1><p>Frontend not found.</p>")


@app.get("/api/health")
async def health_check():
    """Health check endpoint (public)."""
    return {
        "status": "healthy",
        "service": "Banking Analytics Assistant",
        "ollama_url": settings.OLLAMA_BASE_URL,
        "model": settings.OLLAMA_MODEL,
    }


@app.post("/api/login")
async def login(req: LoginRequest):
    """Authenticate a user with persona + password."""
    success, error = authenticate_persona(req.persona, req.password)
    if not success:
        raise HTTPException(status_code=401, detail=error or "Invalid credentials")

    token = create_session(req.persona)
    persona_config = get_persona(PersonaType(req.persona))

    return {
        "token": token,
        "persona": req.persona,
        "display_name": persona_config.display_name,
        "description": persona_config.description,
        "allowed_operations": persona_config.allowed_operations,
        "can_access_pii": persona_config.can_access_pii,
    }


@app.post("/api/logout")
async def logout(request: Request):
    """Log out — invalidate session."""
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        token = auth[7:]
        active_sessions.pop(token, None)
    return {"status": "logged_out"}


# ── Protected Routes ─────────────────────────────────────────────────

@app.get("/api/db/status")
async def db_status(user: dict = Depends(get_current_user)):
    """Check database connection status."""
    return test_connection()


@app.get("/api/personas")
async def list_personas():
    """List available personas (public — for login page)."""
    result = {}
    for ptype, config in PERSONAS.items():
        result[ptype.value] = {
            "display_name": config.display_name,
            "description": config.description,
            "allowed_operations": config.allowed_operations,
            "can_access_pii": config.can_access_pii,
        }
    return result


@app.post("/api/query", response_model=QueryResponse)
async def process_query(req: QueryRequest, request: Request, user: dict = Depends(get_current_user)):
    """Process a natural language query (requires auth)."""
    persona_type = PersonaType(user["persona"])
    ip_address = request.client.host if request.client else None

    logger.info(f"Query from {persona_type.value} ({ip_address}): {req.prompt[:100]}...")

    result = await query_ollama(
        user_prompt=req.prompt,
        persona_type=persona_type,
        ip_address=ip_address,
    )

    return QueryResponse(
        sql=result.get("sql"),
        chart_type=result.get("chart_type"),
        chart_title=result.get("chart_title"),
        explanation=result.get("explanation"),
        query_type=result.get("query_type"),
        tables_accessed=result.get("tables_accessed"),
        execution_time_ms=result.get("execution_time_ms"),
        status=result.get("status", "error"),
        error=result.get("error"),
    )


@app.post("/api/execute")
async def execute_sql(req: ExecuteRequest, request: Request, user: dict = Depends(get_current_user)):
    """Execute a generated SQL query against the database (requires auth)."""
    persona_type = PersonaType(user["persona"])
    ip_address = request.client.host if request.client else None
    logger.info(f"Executing SQL for {persona_type.value} ({ip_address})")

    from backend.personas import validate_query_for_persona
    is_valid, denial_reason = validate_query_for_persona(req.sql, persona_type)
    if not is_valid:
        return {"success": False, "error": denial_reason}

    result = execute_and_format(
        sql=req.sql,
        persona_type=persona_type,
        max_rows=200,
    )
    return result


@app.get("/api/audit/logs")
async def audit_logs(limit: int = 50, user: dict = Depends(get_current_user)):
    """Retrieve recent audit logs (requires auth)."""
    return {
        "logs": get_audit_logs(limit),
        "count": len(get_audit_logs(limit)),
    }


@app.get("/api/audit/stats")
async def audit_stats(user: dict = Depends(get_current_user)):
    """Get aggregated audit statistics."""
    return get_audit_stats()


@app.get("/api/schema")
async def get_schema(user: dict = Depends(get_current_user)):
    """Return the database schema info."""
    from backend.schema_context import BANKING_SCHEMA, PII_COLUMNS
    return {
        "schema": BANKING_SCHEMA,
        "pii_columns": PII_COLUMNS,
        "tables": [
            {"name": "branches", "description": "Bank branch locations"},
            {"name": "customers", "description": "Customer information (contains PII)"},
            {"name": "accounts", "description": "Customer bank accounts"},
            {"name": "transactions", "description": "Financial transactions"},
            {"name": "loans", "description": "Loan records"},
            {"name": "loan_payments", "description": "Loan payment history"},
            {"name": "employees", "description": "Bank employee records"},
            {"name": "audit_logs", "description": "Query audit trail"},
        ],
    }


@app.get("/api/samples")
async def get_sample_queries():
    """Return sample queries (public)."""
    return {
        "executive": [
            "Show me total deposits by branch region",
            "What is the monthly transaction trend for 2025?",
            "What percentage of loans are active vs closed?",
            "Top 5 branches by total account balance",
            "Show loan distribution by type",
            "Average risk score by customer type",
            "Transaction volume by channel",
            "Total outstanding loan balance by region",
        ],
        "db_admin": [
            "List all customers with KYC status pending",
            "Insert a new branch in Chandigarh",
            "Update risk score for customer_id 3 to 4.5",
            "Show all failed transactions",
            "Delete closed loan records older than 2023",
            "Create an index on transactions for faster lookup",
            "Show PII details for customer_id 1",
            "Count of accounts by status and type",
        ],
    }


# ── Run with Uvicorn ─────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "backend.app:app",
        host=settings.APP_HOST,
        port=settings.APP_PORT,
        reload=True,
    )
