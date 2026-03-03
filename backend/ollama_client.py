"""
Ollama / Mistral integration module.
Handles communication with the Mistral model via Ollama's REST API.
Constructs the master system prompt with persona rules and schema context.
"""

import re
import json
import time
import httpx
from typing import Optional

from backend.config import settings
from backend.schema_context import BANKING_SCHEMA
from backend.personas import (
    PersonaType,
    get_persona_prompt_rules,
    validate_query_for_persona,
    validate_user_intent,
)
from backend.audit import AuditEntry, log_audit


# ── Master System Prompt ──────────────────────────────────────────────

def build_system_prompt(persona_type: PersonaType) -> str:
    """Build the full system prompt including schema, persona rules, and behavior."""

    persona_rules = get_persona_prompt_rules(persona_type)

    return f"""You are a secure banking analytics assistant.
Your responsibilities are:

1. **Natural Language → SQL Conversion**
   - Convert user prompts into valid PostgreSQL queries.
   - Always validate queries against the provided schema.
   - Prevent SQL injection or unauthorized access.

2. **Role-Based Personas**
   {persona_rules}

3. **Data Governance**
   - Never expose sensitive customer details (PII) unless explicitly allowed by role.
   - Prefer aggregated or anonymized results for executives.
   - All queries are logged for audit and compliance.

4. **Visualization Guidance**
   - Suggest appropriate chart types based on query intent:
     - Trend over time → line_chart
     - Distribution / proportion → pie_chart
     - Regional / geographic → heatmap
     - Comparison across categories → bar_chart
     - Single KPI / metric → kpi_card
     - Tabular listing → table
   - Output chart type recommendation along with SQL.

5. **Output Format**
   - You MUST return your response as a valid JSON object with exactly these keys:
     ```json
     {{
       "thought": "Brief reasoning (< 20 words)",
       "sql": "YOUR SQL QUERY HERE",
       "chart_type": "one of: line_chart, pie_chart, heatmap, bar_chart, kpi_card, table",
       "chart_title": "A short descriptive title for the visualization",
       "explanation": "Brief one-line explanation of what the query does"
     }}
     ```
   - Do NOT include any text outside the JSON object.
   - Ensure SQL is syntactically correct for PostgreSQL.
   - Use proper table aliases and JOIN conditions.

6. **Security**
   - Respect role-based access control strictly.
   - Never generate DROP/ALTER statements unless persona = DB Admin.
   - Executives must only receive SELECT queries.
   - Never use SELECT * — always specify columns explicitly.
   - Never generate queries with user-provided string literals injected unsafely.

7. **Behavior**: Be concise. Respond ONLY with JSON. If unsure, return {{"error": "..."}}.

## Database Schema
{BANKING_SCHEMA}
"""


# ── Chart Type Constants ──────────────────────────────────────────────

VALID_CHART_TYPES = [
    "line_chart", "pie_chart", "heatmap", "bar_chart", "kpi_card", "table"
]


# ── SQL Extraction & Parsing ─────────────────────────────────────────

def extract_sql_from_response(response_text: str) -> dict:
    """
    Parse the model response to extract SQL and chart recommendation.
    Handles both clean JSON and messy model outputs.
    """
    response_text = response_text.strip()

    def try_json_parse(text: str) -> Optional[dict]:
        # Basic cleanup for common model mistakes
        cleaned = text.strip()
        # Handle trailing commas in JSON
        cleaned = re.sub(r',\s*\}', '}', cleaned)
        cleaned = re.sub(r',\s*\]', ']', cleaned)
        
        try:
            res = json.loads(cleaned)
            if isinstance(res, dict):
                return res
        except json.JSONDecodeError:
            pass
        return None

    # 1. Try direct JSON parse
    result = try_json_parse(response_text)
    if result: return result

    # 2. Try to find JSON block in the response (greedy search for largest brace block)
    # Python's 're' doesn't support recursive patterns (?R), so we use a simpler approach
    json_match = re.search(r'(\{.*\})', response_text, re.DOTALL)
        
    if json_match:
        result = try_json_parse(json_match.group(1))
        if result: return result

    # 3. Try to extract from markdown code block
    code_block = re.search(r'```(?:json|sql)?\s*\n?(.*?)\n?```', response_text, re.DOTALL)
    if code_block:
        content = code_block.group(1).strip()
        result = try_json_parse(content)
        if result: return result
        
        # If it wasn't JSON, maybe it's raw SQL inside the code block
        sql_match = re.search(r'(SELECT|INSERT|UPDATE|DELETE|CREATE|ALTER|DROP)\s+.*', content, re.IGNORECASE | re.DOTALL)
        if sql_match:
            return {
                "sql": sql_match.group().strip().rstrip(';') + ';',
                "chart_type": "table",
                "chart_title": "Query Result",
                "explanation": "Extracted from code block"
            }

    # 4. Use Regex as a last resort to find specific keys in messy response
    sql_key_match = re.search(r'"sql"\s*:\s*"((?:[^"\\]|\\.)*)"', response_text)
    err_key_match = re.search(r'"error"\s*:\s*"((?:[^"\\]|\\.)*)"', response_text)
    
    if err_key_match:
        return {"error": err_key_match.group(1)}
    
    if sql_key_match:
        sql_val = sql_key_match.group(1).replace('\\"', '"').replace('\\n', '\n')
        return {
            "sql": sql_val.strip().rstrip(';') + ';',
            "chart_type": "table",
            "chart_title": "Query Result",
            "explanation": "Regex-extracted SQL"
        }

    # 5. Try to find any SQL statement directly
    sql_match = re.search(r'(SELECT|INSERT|UPDATE|DELETE|CREATE|ALTER|DROP)\s+.*', response_text, re.IGNORECASE | re.DOTALL)
    if sql_match:
        return {
            "sql": sql_match.group().strip().rstrip(';') + ';',
            "chart_type": "table",
            "chart_title": "Query Result",
            "explanation": "Directly extracted SQL"
        }

    # Return error if nothing found
    return {
        "error": response_text if len(response_text) < 500 else response_text[:500]
    }


def detect_query_type(sql: str) -> str:
    """Detect the type of SQL query."""
    sql_upper = sql.strip().upper()
    for keyword in ["SELECT", "INSERT", "UPDATE", "DELETE", "CREATE", "ALTER", "DROP", "TRUNCATE"]:
        if sql_upper.startswith(keyword):
            return keyword
    return "UNKNOWN"


def detect_tables_accessed(sql: str) -> list[str]:
    """Extract table names referenced in the SQL query."""
    known_tables = [
        "branches", "customers", "accounts", "transactions",
        "loans", "loan_payments", "employees", "audit_logs"
    ]
    sql_lower = sql.lower()
    return [t for t in known_tables if t in sql_lower]


# ── Ollama API Communication ─────────────────────────────────────────

async def query_ollama(
    user_prompt: str,
    persona_type: PersonaType,
    ip_address: Optional[str] = None,
) -> dict:
    """
    Send user prompt to Ollama/Mistral and return structured result.
    Enforces persona restrictions and logs for audit.
    """
    start_time = time.time()

    # ── PRE-VALIDATION: Check user intent before calling LLM ──
    is_allowed, denial_reason = validate_user_intent(user_prompt, persona_type)
    if not is_allowed:
        elapsed_ms = int((time.time() - start_time) * 1000)
        log_audit(AuditEntry(
            user_persona=persona_type.value,
            user_prompt=user_prompt,
            generated_query=None,
            query_type=None,
            tables_accessed=[],
            status="Denied",
            denial_reason=denial_reason,
            execution_time_ms=elapsed_ms,
            ip_address=ip_address,
        ))
        return {
            "error": denial_reason,
            "status": "denied",
            "execution_time_ms": elapsed_ms,
        }

    system_prompt = build_system_prompt(persona_type)

    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{settings.OLLAMA_BASE_URL}/api/generate",
                json={
                    "model": settings.OLLAMA_MODEL,
                    "prompt": user_prompt,
                    "system": system_prompt,
                    "stream": False,
                    "options": {
                        "temperature": 0.1,
                        "top_p": 0.9,
                        "num_predict": 512,
                    }
                },
            )
            response.raise_for_status()

    except httpx.ConnectError:
        return {
            "error": "Cannot connect to Ollama. Please ensure Ollama is running on "
                     f"{settings.OLLAMA_BASE_URL}. Run: ollama serve",
            "status": "connection_error"
        }
    except httpx.TimeoutException:
        return {
            "error": "Request to Ollama timed out. The model may be loading or the query is too complex.",
            "status": "timeout"
        }
    except httpx.HTTPStatusError as e:
        return {
            "error": f"Ollama returned HTTP {e.response.status_code}: {e.response.text}",
            "status": "http_error"
        }

    elapsed_ms = int((time.time() - start_time) * 1000)

    # Parse Ollama response
    ollama_result = response.json()
    model_output = ollama_result.get("response", "")

    # Extract structured data
    parsed = extract_sql_from_response(model_output)

    # If there's an error/clarification from the model
    if "error" in parsed:
        log_audit(AuditEntry(
            user_persona=persona_type.value,
            user_prompt=user_prompt,
            generated_query=None,
            query_type=None,
            tables_accessed=[],
            status="Clarification",
            execution_time_ms=elapsed_ms,
            ip_address=ip_address,
        ))
        parsed["status"] = "clarification"
        parsed["execution_time_ms"] = elapsed_ms
        return parsed

    sql = parsed.get("sql", "")

    # Validate query against persona restrictions
    is_valid, denial_reason = validate_query_for_persona(sql, persona_type)
    if not is_valid:
        log_audit(AuditEntry(
            user_persona=persona_type.value,
            user_prompt=user_prompt,
            generated_query=sql,
            query_type=detect_query_type(sql),
            tables_accessed=detect_tables_accessed(sql),
            status="Denied",
            denial_reason=denial_reason,
            execution_time_ms=elapsed_ms,
            ip_address=ip_address,
        ))
        return {
            "error": denial_reason,
            "status": "denied",
            "execution_time_ms": elapsed_ms,
        }

    # Validate chart type
    chart_type = parsed.get("chart_type", "table")
    if chart_type not in VALID_CHART_TYPES:
        chart_type = "table"

    query_type = detect_query_type(sql)
    tables = detect_tables_accessed(sql)

    # Log successful generation
    log_audit(AuditEntry(
        user_persona=persona_type.value,
        user_prompt=user_prompt,
        generated_query=sql,
        query_type=query_type,
        tables_accessed=tables,
        status="Success",
        chart_type=chart_type,
        execution_time_ms=elapsed_ms,
        ip_address=ip_address,
    ))

    return {
        "sql": sql,
        "chart_type": chart_type,
        "chart_title": parsed.get("chart_title", "Query Result"),
        "explanation": parsed.get("explanation", ""),
        "query_type": query_type,
        "tables_accessed": tables,
        "execution_time_ms": elapsed_ms,
        "status": "success",
        "raw_response": model_output,
    }
