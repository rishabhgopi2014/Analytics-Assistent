"""
Persona definitions, role-based access control (RBAC), and
pre-validation of user intent before LLM call.
"""

import re
from enum import Enum
from typing import List, Optional
from pydantic import BaseModel


class PersonaType(str, Enum):
    DB_ADMIN = "db_admin"
    EXECUTIVE = "executive"


class PersonaConfig(BaseModel):
    """Configuration for a user persona."""
    name: str
    display_name: str
    allowed_operations: List[str]
    can_access_pii: bool
    description: str
    restricted_tables: List[str] = []
    force_aggregation: bool = False
    password: str = ""  # Simple password for login


# Persona definitions
PERSONAS = {
    PersonaType.DB_ADMIN: PersonaConfig(
        name="db_admin",
        display_name="Database Administrator",
        allowed_operations=["SELECT", "INSERT", "UPDATE", "DELETE", "CREATE", "ALTER", "DROP"],
        can_access_pii=True,
        description="Full CRUD access. Can view all data including PII. Can modify schema and data.",
        restricted_tables=[],
        force_aggregation=False,
        password="admin@123",
    ),
    PersonaType.EXECUTIVE: PersonaConfig(
        name="executive",
        display_name="Executive",
        allowed_operations=["SELECT"],
        can_access_pii=False,
        description="Read-only access. Cannot view PII. Results should be aggregated/anonymized.",
        restricted_tables=["audit_logs"],
        force_aggregation=True,
        password="exec@123",
    ),
}


# Dangerous SQL keywords that only DB Admin can use
DANGEROUS_KEYWORDS = [
    "DROP", "ALTER", "TRUNCATE", "DELETE", "INSERT", "UPDATE",
    "CREATE", "GRANT", "REVOKE", "EXECUTE", "EXEC"
]

# Destructive intent words in natural language prompts
DESTRUCTIVE_INTENT_PATTERNS = [
    r'\bdelete\b', r'\bdrop\b', r'\bremove\b', r'\btruncate\b',
    r'\berase\b', r'\bwipe\b', r'\bdestroy\b', r'\bpurge\b',
    r'\balter\b', r'\bmodify\b', r'\brename\b',
    r'\binsert\b', r'\badd\s+(?:a\s+)?(?:new|record|row|entry|data)\b',
    r'\bcreate\b', r'\bupdate\b', r'\bchange\b', r'\bset\b.*\bto\b',
    r'\bgrant\b', r'\brevoke\b',
]


def get_persona(persona_type: PersonaType) -> PersonaConfig:
    """Get persona configuration by type."""
    return PERSONAS[persona_type]


def validate_user_intent(prompt: str, persona_type: PersonaType) -> tuple[bool, Optional[str]]:
    """
    Pre-validate the user's natural language prompt against persona restrictions.
    This catches destructive intent BEFORE sending to the LLM.
    Returns (is_allowed, denial_reason).
    """
    if persona_type == PersonaType.DB_ADMIN:
        return True, None  # DB Admin can do everything

    prompt_lower = prompt.lower().strip()

    for pattern in DESTRUCTIVE_INTENT_PATTERNS:
        if re.search(pattern, prompt_lower, re.IGNORECASE):
            matched_word = re.search(pattern, prompt_lower, re.IGNORECASE).group()
            return False, (
                f"Access denied: Your request appears to involve a destructive or "
                f"write operation ('{matched_word.strip()}'). The Executive role is "
                f"read-only and can only perform SELECT queries. "
                f"Please switch to the DB Admin role for data modification operations."
            )

    return True, None


def validate_query_for_persona(query: str, persona_type: PersonaType) -> tuple[bool, Optional[str]]:
    """
    Validate a generated SQL query against persona restrictions.
    This is the second layer — catches cases where the LLM ignores instructions.
    Returns (is_valid, denial_reason).
    """
    persona = get_persona(persona_type)
    query_upper = query.upper().strip()

    # Check for dangerous operations
    if persona_type == PersonaType.EXECUTIVE:
        for keyword in DANGEROUS_KEYWORDS:
            if f" {keyword} " in f" {query_upper} " or query_upper.startswith(f"{keyword} "):
                return False, (
                    f"Access denied: '{keyword}' operations are not permitted "
                    f"for the {persona.display_name} role. "
                    f"Only SELECT queries are allowed."
                )

        # Extra safety: ensure it starts with SELECT or WITH
        allowed_starts = ["SELECT", "WITH"]
        if not any(query_upper.startswith(s) for s in allowed_starts):
            if query_upper.startswith("{"):
                return False, (
                    "Internal error: The model returned code in an unexpected format (JSON instead of SQL). "
                    "Please try rephrasing your request."
                )
            return False, (
                f"Access denied: Only SELECT queries are permitted for the "
                f"{persona.display_name} role. Queries starting with "
                f"'{query_upper.split()[0] if query_upper.split() else 'EMPTY'}' are not allowed."
            )

    # Check for restricted tables
    for table in persona.restricted_tables:
        if table.upper() in query_upper:
            return False, (
                f"Access denied: The '{table}' table is restricted "
                f"for the {persona.display_name} role."
            )

    return True, None


def authenticate_persona(persona: str, password: str) -> tuple[bool, Optional[str]]:
    """
    Authenticate a user with persona + password.
    Returns (success, error_message).
    """
    try:
        persona_type = PersonaType(persona)
    except ValueError:
        return False, f"Unknown persona: {persona}"

    config = PERSONAS[persona_type]
    if config.password == password:
        return True, None
    return False, "Invalid password"


def get_persona_prompt_rules(persona_type: PersonaType) -> str:
    """Generate persona-specific rules for the system prompt."""
    persona = get_persona(persona_type)

    rules = f"""
## Active Persona: {persona.display_name}
- Allowed SQL operations: {', '.join(persona.allowed_operations)}
- PII access: {'ALLOWED' if persona.can_access_pii else 'DENIED - You MUST use aggregation functions (COUNT, SUM, AVG) or exclude PII columns.'}
"""

    if persona_type == PersonaType.EXECUTIVE:
        rules += """
- You MUST ONLY generate SELECT queries.
- NEVER include DROP, ALTER, DELETE, INSERT, UPDATE, CREATE, TRUNCATE, or any DDL/DML statements.
- Even if the user asks for delete, drop, insert, update — you MUST REFUSE and explain that the Executive role is read-only.
- If the user requests a destructive operation, respond with: {"error": "Access denied: Executive role only supports SELECT queries."}
- For customer-related queries:
  * NEVER include: first_name, last_name, email, phone, pan_number, aadhar_number, date_of_birth, address
  * USE: customer_id, customer_type, risk_score, kyc_status, city, state, or aggregated values
- Prefer aggregated/summary results (COUNT, SUM, AVG, GROUP BY).
- You CANNOT access the audit_logs table.
"""
    elif persona_type == PersonaType.DB_ADMIN:
        rules += """
- You have full CRUD access (CREATE, READ, UPDATE, DELETE).
- You CAN access all tables and columns including PII data.
- You CAN generate DDL statements (CREATE, ALTER, DROP) when requested.
- You CAN generate DML statements (INSERT, UPDATE, DELETE) when requested.
- Use caution with destructive operations and confirm intent.
"""

    return rules
