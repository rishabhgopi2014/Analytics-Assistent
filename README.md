# Banking Analytics Assistant 🏦

> AI-powered secure banking analytics with **Mistral** via **Ollama** — role-based SQL generation, data governance, and visualization guidance.

![Python](https://img.shields.io/badge/Python-3.10+-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.109-green)
![Ollama](https://img.shields.io/badge/Ollama-Mistral-purple)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15+-orange)

---

## 🎯 Features

| Feature | Description |
|---------|-------------|
| **Natural Language → SQL** | Convert plain English queries to valid PostgreSQL |
| **Role-Based Personas** | DB Admin (full CRUD) and Executive (read-only) |
| **Data Governance** | PII masking, aggregation enforcement, audit logging |
| **Visualization Guidance** | Chart type recommendations (line, bar, pie, heatmap, KPI) |
| **Security** | SQL injection prevention, RBAC enforcement, query validation |
| **Audit Trail** | Every query logged for compliance and review |

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────┐
│                  Frontend (HTML/CSS/JS)              │
│  ┌──────────┐ ┌──────────┐ ┌───────────┐           │
│  │ Persona  │ │  Query   │ │  Results  │           │
│  │ Selector │ │  Input   │ │  Display  │           │
│  └──────────┘ └──────────┘ └───────────┘           │
└─────────────────────┬───────────────────────────────┘
                      │ REST API
┌─────────────────────┴───────────────────────────────┐
│                 FastAPI Backend                      │
│  ┌──────────┐ ┌──────────┐ ┌───────────┐           │
│  │  RBAC    │ │  Ollama  │ │  Audit    │           │
│  │ Personas │ │  Client  │ │  Logger   │           │
│  └──────────┘ └──────────┘ └───────────┘           │
└─────────────────────┬───────────────────────────────┘
                      │
┌─────────────────────┴───────────────────────────────┐
│              Ollama (Mistral Model)                  │
│  ┌──────────────────────────────────────────┐       │
│  │ Master System Prompt + Schema Context    │       │
│  │ + Persona Rules + Governance Policies    │       │
│  └──────────────────────────────────────────┘       │
└─────────────────────────────────────────────────────┘
```

---

## 🚀 Quick Start

### Prerequisites

1. **Python 3.10+**
2. **Ollama** installed and running ([Install Ollama](https://ollama.ai/download))
3. **PostgreSQL** (optional, for executing generated queries)

### Step 1: Install Ollama & Pull Mistral

```bash
# Install Ollama (if not already installed)
# Download from https://ollama.ai/download

# Pull the Mistral model
ollama pull mistral

# Verify it's running
ollama list
```

### Step 2: Setup the Project

```bash
# Navigate to the project directory
cd Analytics-Assistent

# Create virtual environment
python -m venv venv

# Activate (Windows)
.\venv\Scripts\activate

# Activate (macOS/Linux)
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### Step 3: Configure Environment

```bash
# Copy the example env file
copy .env.example .env

# Edit .env with your settings (Ollama URL, PostgreSQL credentials, etc.)
```

### Step 4: Run the Application

```bash
# Start the server
python -m backend.app

# Or use uvicorn directly
uvicorn backend.app:app --host 0.0.0.0 --port 8000 --reload
```

### Step 5: Open the Dashboard

Navigate to **http://localhost:8000** in your browser.

---

## 📊 Database Schema

The application includes a comprehensive banking schema:

| Table | Description |
|-------|-------------|
| `branches` | Bank branch locations (10 branches across India) |
| `customers` | Customer information **(contains PII)** |
| `accounts` | Bank accounts (Savings, Current, FD, RD) |
| `transactions` | Financial transactions (Credit, Debit, Transfer) |
| `loans` | Loan records (Home, Personal, Vehicle, Business) |
| `loan_payments` | Monthly loan payment tracking |
| `employees` | Bank employee records |
| `audit_logs` | Query audit trail for compliance |

To set up the PostgreSQL database:

```bash
psql -U postgres -c "CREATE DATABASE banking_analytics;"
psql -U postgres -d banking_analytics -f database/schema.sql
```

---

## 👤 Personas

### Executive (Read-Only)
- ✅ SELECT queries only
- ❌ No PII access (names, emails, phone, PAN, Aadhar)
- ✅ Aggregated/anonymized results preferred
- ❌ Cannot access audit_logs table

### DB Admin (Full CRUD)
- ✅ Full CRUD: SELECT, INSERT, UPDATE, DELETE
- ✅ DDL: CREATE, ALTER, DROP
- ✅ PII access allowed
- ✅ All tables accessible

---

## 📝 Example Queries

**Executive:**
- "Show me total deposits by branch region"
- "What is the monthly transaction trend for 2025?"
- "Loan distribution by type"
- "Top 5 branches by total account balance"

**DB Admin:**
- "List all customers with KYC status pending"
- "Insert a new branch in Chandigarh, Punjab, North region"
- "Update risk score for customer_id 3 to 4.5"
- "Show PII details for customer_id 1"

---

## 🔐 Security & Governance

1. **RBAC Enforcement** — Queries are validated against persona permissions before returning
2. **PII Protection** — Executive queries are blocked from accessing sensitive columns
3. **SQL Injection Prevention** — Queries are sanitized; only schema-validated SQL is generated
4. **Audit Logging** — Every query (successful, denied, or clarification) is logged with timestamp, persona, and IP
5. **Dangerous Operation Blocking** — DROP/ALTER/DELETE blocked for non-admin personas

---

## 🛠️ API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/health` | Health check |
| `GET` | `/api/personas` | List available personas |
| `POST` | `/api/query` | Process natural language query |
| `GET` | `/api/schema` | Get database schema info |
| `GET` | `/api/samples` | Get sample queries per persona |
| `GET` | `/api/audit/logs` | Retrieve audit logs |
| `GET` | `/api/audit/stats` | Get audit statistics |

---

## 📁 Project Structure

```
Analytics-Assistent/
├── backend/
│   ├── __init__.py
│   ├── app.py              # FastAPI application
│   ├── config.py            # Configuration / settings
│   ├── ollama_client.py     # Mistral/Ollama integration
│   ├── personas.py          # RBAC persona definitions
│   ├── schema_context.py    # Database schema for prompts
│   └── audit.py             # Audit logging
├── frontend/
│   ├── index.html           # Dashboard UI
│   ├── styles.css           # Premium dark theme
│   └── app.js               # Frontend logic
├── database/
│   └── schema.sql           # PostgreSQL schema + seed data
├── logs/                    # Audit log files (auto-created)
├── .env.example             # Environment variable template
├── requirements.txt         # Python dependencies
└── README.md                # This file
```

---

## License

MIT License
