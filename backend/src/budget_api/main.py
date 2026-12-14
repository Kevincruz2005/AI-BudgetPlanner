from typing import Annotated, Any

import httpx
from fastapi import FastAPI, HTTPException, Path
from fastapi.middleware.cors import CORSMiddleware
from google.genai.errors import APIError
from sqlalchemy import select
from sqlalchemy.orm import Session

from budget_api.db import engine
from budget_api.graph import run_chat
from budget_api.models import Base, Budget, Expense, MonthPlan
from budget_api.schemas import (
    BudgetIn,
    ChatRequest,
    ChatResponse,
    ExpenseCreate,
    ExpenseRead,
    MonthPlanIn,
    MonthSummary,
)
from budget_api.summary import month_summary

Base.metadata.create_all(engine)

app=FastAPI(title="AI Budget Planner")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)
Month = Annotated[str, Path(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")]

@app.get("/health")
def health() -> dict[str, str]:
    return {"status":"ok"}

@app.post("/expenses",response_model=ExpenseRead,status_code=201)
def create_expense(expense: ExpenseCreate) -> Expense:
    with Session(engine) as session:
        row=Expense(**expense.model_dump())
        session.add(row)
        session.commit()
        session.refresh(row)
        return row

@app.get("/expenses",response_model=list[ExpenseRead])
def list_expenses() -> list[Expense]:
    with Session(engine) as session:
        return list(session.scalars(select(Expense).order_by(Expense.spent_on,Expense.id)).all())

@app.get("/expenses/{expense_id}",response_model=ExpenseRead)
def get_expense(expense_id: int) -> Expense:
    with Session(engine) as session:
        row =session.get(Expense, expense_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Expense not found")
        return row

@app.put("/expenses/{expense_id}",response_model=ExpenseRead)
def update_expense(expense_id: int, expense: ExpenseCreate) -> Expense:
    with Session(engine) as session:
        row =session.get(Expense,expense_id)
        if row is None:
            raise HTTPException(status_code=404,detail="Expense not found")
        for name, value in expense.model_dump().items():
            setattr(row,name,value)
        session.commit()
        session.refresh(row)
        return row

@app.delete("/expenses/{expense_id}", status_code=204)
def delete_expense(expense_id: int) -> None:
    with Session(engine) as session:
        row = session.get(Expense, expense_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Expense not found")
        session.delete(row)
        session.commit()


@app.put("/months/{month}", response_model=MonthPlanIn)
def set_month_plan(month: Month, plan: MonthPlanIn) -> MonthPlanIn:
    with Session(engine) as session:
        session.merge(MonthPlan(month=month,**plan.model_dump()))
        session.commit()
        return plan


@app.put("/months/{month}/budgets/{category}",response_model=BudgetIn)
def set_budget(month: Month, category: str, budget: BudgetIn) -> BudgetIn:
    with Session(engine) as session:
        session.merge(Budget(month=month, category=category,amount=budget.amount))
        session.commit()
        return budget


@app.get("/months/{month}/summary",response_model=MonthSummary)
def get_summary(month: Month) -> MonthSummary:
    with Session(engine) as session:
        return month_summary(session, month)


def _classify_llm_error(exc: Exception) -> HTTPException:
    cause = exc.__cause__
    text = f"{exc} {cause or ''}".lower()

    for err in (exc, cause):
        if isinstance(err, APIError):
            if err.code == 429:
                return HTTPException(
                    status_code=429,
                    detail="AI service rate limit reached. Please try again shortly.",
                )
            if err.code in (408, 504):
                return HTTPException(
                    status_code=504,
                    detail="AI service timed out. Please try again.",
                )
        if isinstance(err, (TimeoutError, httpx.TimeoutException)):
            return HTTPException(
                status_code=504,
                detail="AI service timed out. Please try again.",
            )

    if "429" in text or "rate limit" in text or "resource_exhausted" in text:
        return HTTPException(
            status_code=429,
            detail="AI service rate limit reached. Please try again shortly.",
        )
    if "timeout" in text or "timed out" in text or "deadline" in text:
        return HTTPException(
            status_code=504,
            detail="AI service timed out. Please try again.",
        )
    return HTTPException(
        status_code=502,
        detail="AI service could not complete the request. Please try again.",
    )


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> dict[str, Any]:
    try:
        if request.confirm is None:
            return run_chat(request.message, request.session_id)
        return run_chat(request.message, request.session_id, confirm=request.confirm)
    except Exception as exc:
        raise _classify_llm_error(exc) from exc
