"""
PII masking module for data governance.
Masks sensitive columns in query results for Executive persona.
"""

import re
from typing import Optional

from backend.schema_context import PII_COLUMNS


# ── Masking Strategies ──────────────────────────────────────────────

def mask_email(email: str) -> str:
    """Mask email address: r*****@email.com"""
    if not email or "@" not in email:
        return "****@****.***"
    local, domain = email.split("@", 1)
    if len(local) <= 1:
        return f"*@{domain}"
    return f"{local[0]}{'*' * (len(local) - 1)}@{domain}"


def mask_phone(phone: str) -> str:
    """Mask phone number: ******3210"""
    if not phone:
        return "**********"
    digits = re.sub(r'\D', '', phone)
    if len(digits) <= 4:
        return "****"
    return "*" * (len(digits) - 4) + digits[-4:]


def mask_name(name: str) -> str:
    """Mask name: R****"""
    if not name:
        return "****"
    if len(name) <= 1:
        return name[0] + "***"
    return name[0] + "*" * (len(name) - 1)


def mask_pan(pan: str) -> str:
    """Mask PAN number: ABCPK****A"""
    if not pan or len(pan) < 10:
        return "**********"
    return pan[:5] + "****" + pan[-1]


def mask_aadhar(aadhar: str) -> str:
    """Mask Aadhar number: ********9012"""
    if not aadhar or len(aadhar) < 12:
        return "************"
    return "*" * 8 + aadhar[-4:]


def mask_dob(dob) -> str:
    """Mask date of birth."""
    return "****-**-**"


def mask_address(address: str) -> str:
    """Mask address."""
    if not address:
        return "****"
    words = address.split()
    if len(words) <= 2:
        return "****"
    return words[0] + " " + " ".join(["****"] * (len(words) - 1))


# ── Column to Masker Mapping ────────────────────────────────────────

MASKERS = {
    "first_name": mask_name,
    "last_name": mask_name,
    "email": mask_email,
    "phone": mask_phone,
    "pan_number": mask_pan,
    "aadhar_number": mask_aadhar,
    "date_of_birth": mask_dob,
    "address": mask_address,
}


# ── Result Masking ──────────────────────────────────────────────────

def mask_pii_in_results(
    columns: list[str],
    rows: list[dict],
    mask: bool = True,
) -> list[dict]:
    """
    Mask PII columns in query result rows.

    Args:
        columns: List of column names in the result.
        rows: List of result row dicts.
        mask: Whether to apply masking (False = return as-is).

    Returns:
        List of rows with PII columns masked.
    """
    if not mask or not rows:
        return rows

    # Find which columns in the result need masking
    all_pii_cols = set()
    for table_cols in PII_COLUMNS.values():
        all_pii_cols.update(table_cols)

    cols_to_mask = set(columns) & all_pii_cols

    if not cols_to_mask:
        return rows

    masked_rows = []
    for row in rows:
        masked_row = dict(row)
        for col in cols_to_mask:
            if col in masked_row and masked_row[col] is not None:
                masker = MASKERS.get(col)
                if masker:
                    masked_row[col] = masker(str(masked_row[col]))
                else:
                    masked_row[col] = "****"
        masked_rows.append(masked_row)

    return masked_rows


def check_pii_in_columns(columns: list[str]) -> list[str]:
    """
    Check which columns in a result set contain PII.
    Returns list of PII column names found.
    """
    all_pii_cols = set()
    for table_cols in PII_COLUMNS.values():
        all_pii_cols.update(table_cols)

    return [col for col in columns if col in all_pii_cols]
