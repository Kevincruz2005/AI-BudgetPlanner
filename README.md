# AI Budget Planner

A full-stack personal budget planner built with **FastAPI**, **PostgreSQL**, **SQLAlchemy**, **LangGraph + LangChain + Gemini**, and **React + Vite + Recharts + AG Grid Community**.

Users can record daily expenses via an Excel-style spreadsheet grid or natural-language chat, set monthly income, category budgets, and savings goals, track 80%/100% budget warnings, and ask questions about their spending. All arithmetic is performed in Python with `Decimal` (never by the LLM).

---

## Architecture & LangGraph Flow

```mermaid
---
config:
  flowchart:
    curve: linear
---
graph TD;
	__start__([<p>__start__</p>]):::first
	router(router)
	chat(chat)
	expense_action(expense_action)
	confirm_delete(confirm_delete)
	report(report)
	__end__([<p>__end__</p>]):::last
	__start__ --> router;
	expense_action -.-> __end__;
	expense_action -.-> confirm_delete;
	router -.-> chat;
	router -.-> expense_action;
	router -.-> report;
	chat --> __end__;
	confirm_delete --> __end__;
	report --> __end__;
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc
```

* **`router`**: Classifies each message into `chat`, `expense_action`, or `report`.
* **`chat`**: Handles greetings, clarifications, and politely declines off-topic questions.
* **`report`**: Read-only agent (`resolve_date_range`, `search_purchases`, `spend_by_date_range`, `highest_spend_day`, `total_by_category`, `budget_and_savings_status`).
* **`expense_action` -> `confirm_delete`**: Adds expenses or looks up a deletion target (`request_delete_expense`), then pauses with `interrupt(...)` until the user confirms or cancels before `delete_expense` executes.
* **Session memory**: `InMemorySaver` persists conversation context per `session_id`, enabling follow-ups such as *"and last week?"* (with relative dates resolved in `Asia/Kolkata`).

---

## Prerequisites

* **Python 3.12** and **[uv](https://docs.astral.sh/uv/)**
* **Node.js** (v20+ recommended) and **npm**
* **PostgreSQL** (local server running on port `5432`)
* A free **Gemini API key** from [Google AI Studio](https://aistudio.google.com/apikey)

---

## Clean-Clone Setup

### 1. Clone the repository
```bash
git clone https://github.com/Kevincruz2005/AI-BudgetPlanner.git
cd AI-BudgetPlanner
```

### 2. Create the PostgreSQL user and both databases
Start PostgreSQL (on Linux with systemd):
```bash
sudo systemctl start postgresql
```

Create the app role and both the main and test databases:
```bash
sudo -iu postgres createuser --pwprompt week1-ai-budget
sudo -iu postgres createdb --owner=week1-ai-budget budget_planner
sudo -iu postgres createdb --owner=week1-ai-budget budget_planner_test
```
*(If your PostgreSQL `pg_hba.conf` uses `scram-sha-256` for `127.0.0.1` / `::1`, the password you enter above goes into `.env` below.)*

### 3. Configure environment files (never commit `.env` or `.env.test`)
From `backend/`:
```bash
cd backend
cp .env.example .env
cp .env.example .env.test
```

Edit **`backend/.env`**:
```env
DB_Pass=your_postgres_password
DB_URL=postgresql+psycopg://week1-ai-budget:${DB_Pass}@localhost:5432/budget_planner
GEMINI_API_KEY=your_gemini_api_key
```

Edit **`backend/.env.test`** (point `DB_URL` to `budget_planner_test`):
```env
DB_Pass=your_postgres_password
DB_URL=postgresql+psycopg://week1-ai-budget:${DB_Pass}@localhost:5432/budget_planner_test
```

### 4. Install backend dependencies & seed sample data
From `backend/`:
```bash
uv sync
uv run --env-file .env python -m budget_api.seed
```
This seeds 18 expenses (Sep–Nov 2026), 3 month plans, and 5 November category budgets.

### 5. Start the backend server
From `backend/`:
```bash
uv run --env-file .env fastapi dev
```
* API: `http://127.0.0.1:8000`
* Swagger Docs: `http://127.0.0.1:8000/docs`

### 6. Start the frontend app
In a second terminal, from `frontend/`:
```bash
cd frontend
npm install
npm run dev
```
* App UI: `http://localhost:5173`

---

## Running Tests & Quality Checks

**Backend tests (14 tests against `budget_planner_test`):**
```bash
cd backend
uv run --env-file .env.test pytest -v
```

**Backend linter:**
```bash
cd backend
uv run ruff check .
```

**Frontend linter & production build:**
```bash
cd frontend
npm run lint
npm run build
```

---

## Key API Endpoints

| Method & Path | Description |
|---|---|
| `GET /health` | Health check |
| `GET /expenses` | List all expenses ordered by date |
| `POST /expenses` | Create an expense (Pydantic validation, `Decimal` money) |
| `GET /expenses/{id}` | Fetch one expense by ID |
| `PUT /expenses/{id}` | Update an expense |
| `DELETE /expenses/{id}` | Delete an expense |
| `PUT /months/{month}` | Set monthly income and savings goal (`YYYY-MM`) |
| `PUT /months/{month}/budgets/{category}` | Set category budget for a month |
| `GET /months/{month}/summary` | Monthly totals, savings, top day, 80%/100% warnings |
| `POST /chat` | Send a chat message + `session_id` (and optional `confirm`) |
