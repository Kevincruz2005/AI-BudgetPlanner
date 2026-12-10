from fastapi import FastAPI
from sqlalchemy.orm import Session
from budget_api.db import engine
from budget_api.models import Base, Expense
from budget_api.schemas import ExpenseCreate, ExpenseRead

Base.metadata.create_all(engine)

app=FastAPI(title="AI Budget Planner")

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
