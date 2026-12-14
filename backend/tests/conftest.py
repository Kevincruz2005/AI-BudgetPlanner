import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.orm import Session

from budget_api.db import engine
from budget_api.main import app
from budget_api.models import Budget, Expense, MonthPlan

assert engine.url.database.endswith("_test"), "Run tests with --env-file .env.test"


@pytest.fixture
def client():
    with Session(engine) as session:
        for table in (Expense, MonthPlan, Budget):
            session.execute(delete(table))
            session.commit()
    return TestClient(app)
