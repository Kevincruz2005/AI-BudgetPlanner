import calendar
from collections import defaultdict
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from budget_api.models import Budget, Expense, MonthPlan
from budget_api.schemas import BudgetStatus, MonthSummary


def month_summary(session: Session, month: str) -> MonthSummary:
    year, mon = map(int, month.split("-"))
    first = date(year, mon, 1)
    last = date(year, mon, calendar.monthrange(year, mon)[1])

    expenses = session.scalars(
        select(Expense).where(Expense.spent_on.between(first, last))
    ).all()
    plan = session.get(MonthPlan, month)
    budgets = session.scalars(select(Budget).where(Budget.month == month)).all()

    by_day = defaultdict(Decimal)
    by_category = defaultdict(Decimal)
    for e in expenses:
        by_day[e.spent_on] += e.amount
        by_category[e.category] += e.amount
    spent = sum(by_day.values(), Decimal(0))
    top_day = max(by_day, key=by_day.get, default=None)

    statuses = []
    for b in budgets:
        used = by_category.get(b.category, Decimal(0))
        percent = round(used * 100 / b.amount, 1)
        if percent >= 100:
            warning = "100%"
        elif percent >= 80:
            warning = "80%"
        else:
            warning = None
        statuses.append(
            BudgetStatus(category=b.category, budget=b.amount, spent=used, percent=percent, warning=warning)
        )

    savings = plan.income - spent if plan else None
    return MonthSummary(
        month=month,
        income=plan.income if plan else None,
        savings_goal=plan.savings_goal if plan else None,
        spent=spent,
        savings=savings,
        goal_met=savings >= plan.savings_goal if plan else None,
        top_day=top_day,
        top_day_spent=by_day.get(top_day, Decimal(0)),
        by_day=dict(sorted(by_day.items())),
        by_category=dict(by_category),
        budgets=statuses,
    )
