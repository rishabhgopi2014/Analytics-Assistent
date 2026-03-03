-- ============================================
-- Banking Analytics Database Schema
-- PostgreSQL
-- ============================================

-- Drop existing tables if they exist
DROP TABLE IF EXISTS audit_logs CASCADE;
DROP TABLE IF EXISTS loan_payments CASCADE;
DROP TABLE IF EXISTS loans CASCADE;
DROP TABLE IF EXISTS transactions CASCADE;
DROP TABLE IF EXISTS accounts CASCADE;
DROP TABLE IF EXISTS customers CASCADE;
DROP TABLE IF EXISTS branches CASCADE;
DROP TABLE IF EXISTS employees CASCADE;

-- ============================================
-- 1. Branches
-- ============================================
CREATE TABLE branches (
    branch_id       SERIAL PRIMARY KEY,
    branch_name     VARCHAR(100) NOT NULL,
    branch_code     VARCHAR(10) UNIQUE NOT NULL,
    city            VARCHAR(50) NOT NULL,
    state           VARCHAR(50) NOT NULL,
    region          VARCHAR(30) NOT NULL,
    country         VARCHAR(50) DEFAULT 'India',
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================
-- 2. Customers (contains PII)
-- ============================================
CREATE TABLE customers (
    customer_id     SERIAL PRIMARY KEY,
    first_name      VARCHAR(50) NOT NULL,         -- PII
    last_name       VARCHAR(50) NOT NULL,         -- PII
    email           VARCHAR(100) UNIQUE,          -- PII
    phone           VARCHAR(20),                  -- PII
    pan_number      VARCHAR(10) UNIQUE,           -- PII / Sensitive
    aadhar_number   VARCHAR(12) UNIQUE,           -- PII / Sensitive
    date_of_birth   DATE,                         -- PII
    gender          VARCHAR(10),
    address         TEXT,                         -- PII
    city            VARCHAR(50),
    state           VARCHAR(50),
    pincode         VARCHAR(10),
    customer_type   VARCHAR(20) DEFAULT 'Individual', -- Individual, Corporate
    risk_score      DECIMAL(5,2),
    kyc_status      VARCHAR(20) DEFAULT 'Pending', -- Verified, Pending, Rejected
    branch_id       INTEGER REFERENCES branches(branch_id),
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================
-- 3. Accounts
-- ============================================
CREATE TABLE accounts (
    account_id      SERIAL PRIMARY KEY,
    account_number  VARCHAR(20) UNIQUE NOT NULL,
    customer_id     INTEGER NOT NULL REFERENCES customers(customer_id),
    account_type    VARCHAR(30) NOT NULL,  -- Savings, Current, FD, RD
    balance         DECIMAL(15,2) DEFAULT 0.00,
    currency        VARCHAR(3) DEFAULT 'INR',
    status          VARCHAR(20) DEFAULT 'Active', -- Active, Dormant, Closed, Frozen
    interest_rate   DECIMAL(5,2),
    branch_id       INTEGER REFERENCES branches(branch_id),
    opened_date     DATE DEFAULT CURRENT_DATE,
    closed_date     DATE,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================
-- 4. Transactions
-- ============================================
CREATE TABLE transactions (
    transaction_id      SERIAL PRIMARY KEY,
    transaction_ref     VARCHAR(30) UNIQUE NOT NULL,
    account_id          INTEGER NOT NULL REFERENCES accounts(account_id),
    transaction_type    VARCHAR(20) NOT NULL,  -- Credit, Debit, Transfer
    amount              DECIMAL(15,2) NOT NULL,
    currency            VARCHAR(3) DEFAULT 'INR',
    description         TEXT,
    channel             VARCHAR(20),  -- ATM, NetBanking, UPI, Branch, Mobile
    status              VARCHAR(20) DEFAULT 'Completed', -- Completed, Pending, Failed, Reversed
    counterparty_account VARCHAR(20),
    transaction_date    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    created_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================
-- 5. Loans
-- ============================================
CREATE TABLE loans (
    loan_id             SERIAL PRIMARY KEY,
    loan_number         VARCHAR(20) UNIQUE NOT NULL,
    customer_id         INTEGER NOT NULL REFERENCES customers(customer_id),
    loan_type           VARCHAR(30) NOT NULL,  -- Home, Personal, Vehicle, Education, Business
    principal_amount    DECIMAL(15,2) NOT NULL,
    interest_rate       DECIMAL(5,2) NOT NULL,
    tenure_months       INTEGER NOT NULL,
    emi_amount          DECIMAL(15,2),
    outstanding_balance DECIMAL(15,2),
    status              VARCHAR(20) DEFAULT 'Active', -- Active, Closed, Default, Restructured
    disbursement_date   DATE,
    maturity_date       DATE,
    branch_id           INTEGER REFERENCES branches(branch_id),
    created_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================
-- 6. Loan Payments
-- ============================================
CREATE TABLE loan_payments (
    payment_id      SERIAL PRIMARY KEY,
    loan_id         INTEGER NOT NULL REFERENCES loans(loan_id),
    payment_date    DATE NOT NULL,
    amount          DECIMAL(15,2) NOT NULL,
    principal_part  DECIMAL(15,2),
    interest_part   DECIMAL(15,2),
    status          VARCHAR(20) DEFAULT 'Paid', -- Paid, Overdue, Waived
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================
-- 7. Employees
-- ============================================
CREATE TABLE employees (
    employee_id     SERIAL PRIMARY KEY,
    employee_code   VARCHAR(10) UNIQUE NOT NULL,
    first_name      VARCHAR(50) NOT NULL,
    last_name       VARCHAR(50) NOT NULL,
    role            VARCHAR(30) NOT NULL,  -- Manager, Teller, Analyst, Admin
    branch_id       INTEGER REFERENCES branches(branch_id),
    email           VARCHAR(100) UNIQUE,
    hire_date       DATE,
    status          VARCHAR(20) DEFAULT 'Active',
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================
-- 8. Audit Logs
-- ============================================
CREATE TABLE audit_logs (
    log_id          SERIAL PRIMARY KEY,
    user_persona    VARCHAR(30) NOT NULL,
    user_identifier VARCHAR(100),
    query_text      TEXT NOT NULL,
    query_type      VARCHAR(20), -- SELECT, INSERT, UPDATE, DELETE
    table_accessed  VARCHAR(50),
    ip_address      VARCHAR(45),
    status          VARCHAR(20) DEFAULT 'Success', -- Success, Denied, Error
    denial_reason   TEXT,
    execution_time_ms INTEGER,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================
-- Indexes for Performance
-- ============================================
CREATE INDEX idx_transactions_account ON transactions(account_id);
CREATE INDEX idx_transactions_date ON transactions(transaction_date);
CREATE INDEX idx_transactions_type ON transactions(transaction_type);
CREATE INDEX idx_accounts_customer ON accounts(customer_id);
CREATE INDEX idx_accounts_branch ON accounts(branch_id);
CREATE INDEX idx_loans_customer ON loans(customer_id);
CREATE INDEX idx_customers_branch ON customers(branch_id);
CREATE INDEX idx_audit_persona ON audit_logs(user_persona);
CREATE INDEX idx_audit_created ON audit_logs(created_at);

-- ============================================
-- Seed Data: Branches
-- ============================================
INSERT INTO branches (branch_name, branch_code, city, state, region) VALUES
('Mumbai Main', 'MUM001', 'Mumbai', 'Maharashtra', 'West'),
('Delhi Central', 'DEL001', 'New Delhi', 'Delhi', 'North'),
('Bangalore Tech Park', 'BLR001', 'Bangalore', 'Karnataka', 'South'),
('Chennai Marina', 'CHN001', 'Chennai', 'Tamil Nadu', 'South'),
('Kolkata Heritage', 'KOL001', 'Kolkata', 'West Bengal', 'East'),
('Pune IT Hub', 'PUN001', 'Pune', 'Maharashtra', 'West'),
('Hyderabad Hi-Tech', 'HYD001', 'Hyderabad', 'Telangana', 'South'),
('Ahmedabad Commerce', 'AHM001', 'Ahmedabad', 'Gujarat', 'West'),
('Jaipur Royal', 'JAI001', 'Jaipur', 'Rajasthan', 'North'),
('Lucknow Nawab', 'LKN001', 'Lucknow', 'Uttar Pradesh', 'North');

-- ============================================
-- Seed Data: Customers
-- ============================================
INSERT INTO customers (first_name, last_name, email, phone, pan_number, aadhar_number, date_of_birth, gender, city, state, pincode, customer_type, risk_score, kyc_status, branch_id) VALUES
('Rajesh', 'Kumar', 'rajesh.kumar@email.com', '9876543210', 'ABCPK1234A', '123456789012', '1985-03-15', 'Male', 'Mumbai', 'Maharashtra', '400001', 'Individual', 2.5, 'Verified', 1),
('Priya', 'Sharma', 'priya.sharma@email.com', '9876543211', 'DEFPS5678B', '234567890123', '1990-07-22', 'Female', 'Delhi', 'Delhi', '110001', 'Individual', 1.8, 'Verified', 2),
('Amit', 'Patel', 'amit.patel@email.com', '9876543212', 'GHIAP9012C', '345678901234', '1982-11-10', 'Male', 'Ahmedabad', 'Gujarat', '380001', 'Individual', 3.2, 'Verified', 8),
('Sneha', 'Reddy', 'sneha.reddy@email.com', '9876543213', 'JKLSR3456D', '456789012345', '1995-01-28', 'Female', 'Hyderabad', 'Telangana', '500001', 'Individual', 1.5, 'Verified', 7),
('TechCorp Solutions', 'Pvt Ltd', 'info@techcorp.com', '9876543214', 'AABCT1234E', '567890123456', '2010-06-01', 'Other', 'Bangalore', 'Karnataka', '560001', 'Corporate', 4.0, 'Verified', 3),
('Meera', 'Nair', 'meera.nair@email.com', '9876543215', 'MNOPN7890F', '678901234567', '1988-09-05', 'Female', 'Chennai', 'Tamil Nadu', '600001', 'Individual', 2.0, 'Verified', 4),
('Vikram', 'Singh', 'vikram.singh@email.com', '9876543216', 'QRSVS1234G', '789012345678', '1979-04-18', 'Male', 'Jaipur', 'Rajasthan', '302001', 'Individual', 3.5, 'Verified', 9),
('Global Trade', 'Corp', 'contact@globaltrade.com', '9876543217', 'AABCG5678H', '890123456789', '2005-02-14', 'Other', 'Mumbai', 'Maharashtra', '400051', 'Corporate', 5.0, 'Verified', 1),
('Ananya', 'Das', 'ananya.das@email.com', '9876543218', 'TUVAD9012I', '901234567890', '1993-12-30', 'Female', 'Kolkata', 'West Bengal', '700001', 'Individual', 1.2, 'Verified', 5),
('Suresh', 'Iyer', 'suresh.iyer@email.com', '9876543219', 'WXYSI3456J', '012345678901', '1975-08-08', 'Male', 'Pune', 'Maharashtra', '411001', 'Individual', 2.8, 'Verified', 6);

-- ============================================
-- Seed Data: Accounts
-- ============================================
INSERT INTO accounts (account_number, customer_id, account_type, balance, status, interest_rate, branch_id, opened_date) VALUES
('ACC1000000001', 1, 'Savings', 250000.00, 'Active', 4.0, 1, '2020-01-15'),
('ACC1000000002', 1, 'Current', 1500000.00, 'Active', 0.0, 1, '2020-06-10'),
('ACC1000000003', 2, 'Savings', 180000.00, 'Active', 4.0, 2, '2019-03-20'),
('ACC1000000004', 3, 'Current', 3200000.00, 'Active', 0.0, 8, '2018-11-05'),
('ACC1000000005', 4, 'Savings', 95000.00, 'Active', 4.5, 7, '2021-07-01'),
('ACC1000000006', 5, 'Current', 15000000.00, 'Active', 0.0, 3, '2015-01-10'),
('ACC1000000007', 6, 'Savings', 420000.00, 'Active', 4.0, 4, '2019-09-18'),
('ACC1000000008', 7, 'Savings', 310000.00, 'Active', 4.0, 9, '2017-04-25'),
('ACC1000000009', 8, 'Current', 28000000.00, 'Active', 0.0, 1, '2012-08-30'),
('ACC1000000010', 9, 'Savings', 75000.00, 'Active', 4.5, 5, '2022-02-14'),
('ACC1000000011', 10, 'FD', 1000000.00, 'Active', 7.0, 6, '2023-01-01'),
('ACC1000000012', 10, 'Savings', 550000.00, 'Active', 4.0, 6, '2020-05-20'),
('ACC1000000013', 3, 'FD', 5000000.00, 'Active', 7.5, 8, '2022-06-15'),
('ACC1000000014', 5, 'FD', 50000000.00, 'Active', 7.0, 3, '2021-03-01'),
('ACC1000000015', 8, 'FD', 100000000.00, 'Active', 7.5, 1, '2020-12-01');

-- ============================================
-- Seed Data: Transactions (sample)
-- ============================================
INSERT INTO transactions (transaction_ref, account_id, transaction_type, amount, description, channel, status, transaction_date) VALUES
('TXN20250101001', 1, 'Credit', 50000.00, 'Salary Credit - Jan 2025', 'NetBanking', 'Completed', '2025-01-01 09:00:00'),
('TXN20250101002', 1, 'Debit', 15000.00, 'Rent Payment', 'UPI', 'Completed', '2025-01-05 10:30:00'),
('TXN20250101003', 2, 'Credit', 200000.00, 'Business Receipt', 'NetBanking', 'Completed', '2025-01-03 14:00:00'),
('TXN20250101004', 3, 'Credit', 45000.00, 'Salary Credit - Jan 2025', 'NetBanking', 'Completed', '2025-01-01 09:15:00'),
('TXN20250101005', 3, 'Debit', 8000.00, 'Online Shopping', 'Mobile', 'Completed', '2025-01-07 16:45:00'),
('TXN20250101006', 4, 'Credit', 500000.00, 'Client Payment', 'NetBanking', 'Completed', '2025-01-02 11:00:00'),
('TXN20250101007', 5, 'Credit', 35000.00, 'Salary Credit - Jan 2025', 'NetBanking', 'Completed', '2025-01-01 09:30:00'),
('TXN20250101008', 6, 'Debit', 1200000.00, 'Vendor Payment', 'NetBanking', 'Completed', '2025-01-04 13:00:00'),
('TXN20250101009', 7, 'Credit', 55000.00, 'Salary Credit - Jan 2025', 'NetBanking', 'Completed', '2025-01-01 09:45:00'),
('TXN20250101010', 8, 'Debit', 25000.00, 'Insurance Premium', 'NetBanking', 'Completed', '2025-01-10 10:00:00'),
('TXN20250102001', 1, 'Debit', 3500.00, 'ATM Withdrawal', 'ATM', 'Completed', '2025-01-12 18:30:00'),
('TXN20250102002', 9, 'Credit', 5000000.00, 'Export Receipt', 'NetBanking', 'Completed', '2025-01-08 15:00:00'),
('TXN20250102003', 10, 'Credit', 28000.00, 'Freelance Income', 'UPI', 'Completed', '2025-01-06 12:00:00'),
('TXN20250102004', 12, 'Credit', 65000.00, 'Salary Credit - Jan 2025', 'NetBanking', 'Completed', '2025-01-01 10:00:00'),
('TXN20250102005', 1, 'Debit', 2200.00, 'Electricity Bill', 'UPI', 'Completed', '2025-01-15 08:00:00'),
('TXN20250201001', 1, 'Credit', 50000.00, 'Salary Credit - Feb 2025', 'NetBanking', 'Completed', '2025-02-01 09:00:00'),
('TXN20250201002', 3, 'Credit', 45000.00, 'Salary Credit - Feb 2025', 'NetBanking', 'Completed', '2025-02-01 09:15:00'),
('TXN20250201003', 5, 'Credit', 35000.00, 'Salary Credit - Feb 2025', 'NetBanking', 'Completed', '2025-02-01 09:30:00'),
('TXN20250201004', 7, 'Credit', 55000.00, 'Salary Credit - Feb 2025', 'NetBanking', 'Completed', '2025-02-01 09:45:00'),
('TXN20250201005', 4, 'Debit', 75000.00, 'Equipment Purchase', 'NetBanking', 'Completed', '2025-02-05 14:30:00');

-- ============================================
-- Seed Data: Loans
-- ============================================
INSERT INTO loans (loan_number, customer_id, loan_type, principal_amount, interest_rate, tenure_months, emi_amount, outstanding_balance, status, disbursement_date, maturity_date, branch_id) VALUES
('LN1000001', 1, 'Home', 5000000.00, 8.5, 240, 43391.00, 4200000.00, 'Active', '2022-03-15', '2042-03-15', 1),
('LN1000002', 2, 'Personal', 300000.00, 12.0, 36, 9965.00, 180000.00, 'Active', '2024-01-10', '2027-01-10', 2),
('LN1000003', 3, 'Business', 10000000.00, 10.5, 60, 214940.00, 7500000.00, 'Active', '2023-06-01', '2028-06-01', 8),
('LN1000004', 7, 'Vehicle', 800000.00, 9.0, 60, 16607.00, 520000.00, 'Active', '2023-09-20', '2028-09-20', 9),
('LN1000005', 10, 'Education', 1200000.00, 7.5, 84, 18594.00, 900000.00, 'Active', '2022-08-01', '2029-08-01', 6),
('LN1000006', 4, 'Personal', 500000.00, 11.5, 24, 23484.00, 0.00, 'Closed', '2023-01-15', '2025-01-15', 7),
('LN1000007', 5, 'Business', 50000000.00, 9.5, 120, 645636.00, 42000000.00, 'Active', '2021-04-01', '2031-04-01', 3),
('LN1000008', 8, 'Business', 25000000.00, 10.0, 84, 413928.00, 18000000.00, 'Active', '2022-02-28', '2029-02-28', 1);

-- ============================================
-- Seed Data: Loan Payments (sample)
-- ============================================
INSERT INTO loan_payments (loan_id, payment_date, amount, principal_part, interest_part, status) VALUES
(1, '2025-01-15', 43391.00, 13641.00, 29750.00, 'Paid'),
(1, '2025-02-15', 43391.00, 13738.00, 29653.00, 'Paid'),
(2, '2025-01-10', 9965.00, 7365.00, 2600.00, 'Paid'),
(2, '2025-02-10', 9965.00, 7439.00, 2526.00, 'Paid'),
(3, '2025-01-01', 214940.00, 149315.00, 65625.00, 'Paid'),
(4, '2025-01-20', 16607.00, 12707.00, 3900.00, 'Paid'),
(5, '2025-01-01', 18594.00, 12969.00, 5625.00, 'Paid'),
(7, '2025-01-01', 645636.00, 313136.00, 332500.00, 'Paid'),
(8, '2025-01-28', 413928.00, 263928.00, 150000.00, 'Paid');

-- ============================================
-- Seed Data: Employees
-- ============================================
INSERT INTO employees (employee_code, first_name, last_name, role, branch_id, email, hire_date) VALUES
('EMP001', 'Arjun', 'Menon', 'Manager', 1, 'arjun.menon@bank.com', '2015-06-01'),
('EMP002', 'Kavita', 'Joshi', 'Analyst', 2, 'kavita.joshi@bank.com', '2018-09-15'),
('EMP003', 'Rahul', 'Verma', 'Admin', 3, 'rahul.verma@bank.com', '2016-03-20'),
('EMP004', 'Deepa', 'Krishnan', 'Teller', 4, 'deepa.k@bank.com', '2020-01-10'),
('EMP005', 'Sanjay', 'Gupta', 'Manager', 5, 'sanjay.gupta@bank.com', '2014-11-25');
