from datetime import date
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ExpenseCreate(BaseModel):
    item: str = Field(min_length=1, max_length=100)
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    category: str = Field(min_length=1, max_length=50)
    spent_on: date
    note: str | None = None

class ExpenseRead(ExpenseCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int

class MonthPlanIn(BaseModel):
    income: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    savings_goal: Decimal = Field(ge=0, max_digits=12, decimal_places=2)

class BudgetIn(BaseModel):
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)

class BudgetStatus(BaseModel):
    category: str
    budget: Decimal
    spent: Decimal
    percent: Decimal
    warning: str | None


class MonthSummary(BaseModel):
    month: str
    income: Decimal | None
    savings_goal: Decimal | None
    spent: Decimal
    savings: Decimal | None
    goal_met: bool | None
    top_day: date | None
    top_day_spent: Decimal
    by_day: dict[date, Decimal]
    by_category: dict[str, Decimal]
    budgets: list[BudgetStatus]


class ChatRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    message: str = Field(min_length=1, max_length=2000)
    session_id: str = Field(min_length=1, max_length=100)
    confirm: bool | None = None


class ChatResponse(BaseModel):
    answer: str
    route: str
    date_range: dict[str, str] | None = None
    rows_used: list[dict[str, Any]] = Field(default_factory=list)
    requires_confirmation: bool = False
    pending_action: dict[str, Any] | None = None
    action_performed: bool = False
