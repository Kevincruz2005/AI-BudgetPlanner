from fastapi import FastAPI
from budget_api.db import engine
from budget_api.models import Base

Base.metadata.create_all(engine)

app=FastAPI(title="AI Budget Planner")

@app.get("/health")
def health():
    return {"status":"ok"}
