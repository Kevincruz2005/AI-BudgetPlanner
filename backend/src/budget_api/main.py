from fastapi import FastAPI,HTTPException
from sqlalchemy import select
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
