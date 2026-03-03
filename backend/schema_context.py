"""
Schema context provider for the LLM.
Provides a compact representation of the banking database schema
that is injected into the Mistral system prompt.
"""

BANKING_SCHEMA = """
-- Banking Analytics Database Schema (PostgreSQL)

TABLE branches (
    branch_id SERIAL PK,
    branch_name VARCHAR(100),
    branch_code VARCHAR(10) UNIQUE,
    city VARCHAR(50),
    state VARCHAR(50),
    region VARCHAR(30),  -- North, South, East, West
    country VARCHAR(50) DEFAULT 'India',
    created_at TIMESTAMP
);

TABLE customers (
    customer_id SERIAL PK,
    first_name VARCHAR(50),          -- PII
    last_name VARCHAR(50),           -- PII
    email VARCHAR(100) UNIQUE,       -- PII
    phone VARCHAR(20),               -- PII
    pan_number VARCHAR(10) UNIQUE,   -- PII / Sensitive
    aadhar_number VARCHAR(12) UNIQUE,-- PII / Sensitive
    date_of_birth DATE,              -- PII
    gender VARCHAR(10),
    address TEXT,                     -- PII
    city VARCHAR(50),
    state VARCHAR(50),
    pincode VARCHAR(10),
    customer_type VARCHAR(20),       -- Individual, Corporate
    risk_score DECIMAL(5,2),
    kyc_status VARCHAR(20),          -- Verified, Pending, Rejected
    branch_id INTEGER FK -> branches(branch_id),
    created_at TIMESTAMP,
    updated_at TIMESTAMP
);

TABLE accounts (
    account_id SERIAL PK,
    account_number VARCHAR(20) UNIQUE,
    customer_id INTEGER FK -> customers(customer_id),
    account_type VARCHAR(30),        -- Savings, Current, FD, RD
    balance DECIMAL(15,2),
    currency VARCHAR(3) DEFAULT 'INR',
    status VARCHAR(20),              -- Active, Dormant, Closed, Frozen
    interest_rate DECIMAL(5,2),
    branch_id INTEGER FK -> branches(branch_id),
    opened_date DATE,
    closed_date DATE,
    created_at TIMESTAMP,
    updated_at TIMESTAMP
);

TABLE transactions (
    transaction_id SERIAL PK,
    transaction_ref VARCHAR(30) UNIQUE,
    account_id INTEGER FK -> accounts(account_id),
    transaction_type VARCHAR(20),    -- Credit, Debit, Transfer
    amount DECIMAL(15,2),
    currency VARCHAR(3) DEFAULT 'INR',
    description TEXT,
    channel VARCHAR(20),             -- ATM, NetBanking, UPI, Branch, Mobile
    status VARCHAR(20),              -- Completed, Pending, Failed, Reversed
    counterparty_account VARCHAR(20),
    transaction_date TIMESTAMP,
    created_at TIMESTAMP
);

TABLE loans (
    loan_id SERIAL PK,
    loan_number VARCHAR(20) UNIQUE,
    customer_id INTEGER FK -> customers(customer_id),
    loan_type VARCHAR(30),           -- Home, Personal, Vehicle, Education, Business
    principal_amount DECIMAL(15,2),
    interest_rate DECIMAL(5,2),
    tenure_months INTEGER,
    emi_amount DECIMAL(15,2),
    outstanding_balance DECIMAL(15,2),
    status VARCHAR(20),              -- Active, Closed, Default, Restructured
    disbursement_date DATE,
    maturity_date DATE,
    branch_id INTEGER FK -> branches(branch_id),
    created_at TIMESTAMP,
    updated_at TIMESTAMP
);

TABLE loan_payments (
    payment_id SERIAL PK,
    loan_id INTEGER FK -> loans(loan_id),
    payment_date DATE,
    amount DECIMAL(15,2),
    principal_part DECIMAL(15,2),
    interest_part DECIMAL(15,2),
    status VARCHAR(20),              -- Paid, Overdue, Waived
    created_at TIMESTAMP
);

TABLE employees (
    employee_id SERIAL PK,
    employee_code VARCHAR(10) UNIQUE,
    first_name VARCHAR(50),
    last_name VARCHAR(50),
    role VARCHAR(30),                -- Manager, Teller, Analyst, Admin
    branch_id INTEGER FK -> branches(branch_id),
    email VARCHAR(100) UNIQUE,
    hire_date DATE,
    status VARCHAR(20),
    created_at TIMESTAMP
);

TABLE audit_logs (
    log_id SERIAL PK,
    user_persona VARCHAR(30),
    user_identifier VARCHAR(100),
    query_text TEXT,
    query_type VARCHAR(20),
    table_accessed VARCHAR(50),
    ip_address VARCHAR(45),
    status VARCHAR(20),
    denial_reason TEXT,
    execution_time_ms INTEGER,
    created_at TIMESTAMP
);

-- PII COLUMNS (must be masked for Executive role):
-- customers: first_name, last_name, email, phone, pan_number, aadhar_number, date_of_birth, address
"""

# Columns marked as PII that must be protected
PII_COLUMNS = {
    "customers": [
        "first_name", "last_name", "email", "phone",
        "pan_number", "aadhar_number", "date_of_birth", "address"
    ]
}
