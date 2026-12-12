from typing import Annotated
from fastapi import FastAPI, HTTPException, Path
from sqlalchemy import select
from sqlalchemy.orm import Session
from budget_api.db import engine
from budget_api.models import Base, Budget, Expense, MonthPlan
from budget_api.schemas import BudgetIn, ExpenseCreate, ExpenseRead,MonthPlanIn, MonthSummary
from budget_api.summary import month_summary

Base.metadata.create_all(engine)

app=FastAPI(title="AI Budget Planner")
Month = Annotated[str, Path(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")]

@app.get("/health")
def health():
    return {"status":"ok"}

@app.post("/expenses",response_model=ExpenseRead,status_code=201)
def create_expense(expense: ExpenseCreate):
    with Session(engine) as session:
        row=Expense(**expense.model_dump())
        session.add(row)
        session.commit()
        session.refresh(row)
        return row

@app.get("/expenses",response_model=list[ExpenseRead])
def list_expenses():
    with Session(engine) as session:
        return session.scalars(select(Expense).order_by(Expense.spent_on,Expense.id)).all()

@app.get("/expenses/{expense_id}",response_model=ExpenseRead)
def get_expense(expense_id:int):
    with Session(engine) as session:
        row =session.get(Expense, expense_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Expense not found")
        return row

@app.put("/expenses/{expense_id}",response_model=ExpenseRead)
def update_expense(expense_id: int, expense: ExpenseCreate):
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
def delete_expense(expense_id: int):
    with Session(engine) as session:
        row = session.get(Expense, expense_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Expense not found")
        session.delete(row)
        session.commit()


@app.put("/months/{month}", response_model=MonthPlanIn)
def set_month_plan(month: Month, plan: MonthPlanIn):
    with Session(engine) as session:
        session.merge(MonthPlan(month=month,**plan.model_dump()))
        session.commit()
        return plan


@app.put("/months/{month}/budgets/{category}",response_model=BudgetIn)
def set_budget(month: Month, category: str, budget: BudgetIn):
    with Session(engine) as session:
        session.merge(Budget(month=month, category=category,amount=budget.amount))
        session.commit()
        return budget


@app.get("/months/{month}/summary",response_model=MonthSummary)
def get_summary(month: Month):
    with Session(engine) as session:
        return month_summary(session, month)
