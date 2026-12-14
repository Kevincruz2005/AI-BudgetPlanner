import calendar
import re
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any
from zoneinfo import ZoneInfo

from langchain_core.tools import tool
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from budget_api.db import engine
from budget_api.models import Expense
from budget_api.schemas import ExpenseCreate
from budget_api.summary import month_summary

IST = ZoneInfo("Asia/Kolkata")
MONTH_PATTERN = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def _ist_today() -> date:
    return datetime.now(IST).date()


def _month_bounds(month: str) -> tuple[date, date]:
    if not MONTH_PATTERN.fullmatch(month):
        raise ValueError("Month must be in YYYY-MM format (01-12).")
    year, mon = map(int, month.split("-"))
    first = date(year, mon, 1)
    last = date(year, mon, calendar.monthrange(year, mon)[1])
    return first, last


def _parse_date(value: str) -> date:
    return date.fromisoformat(value)


def _serialize_expense(row: Expense) -> dict[str, Any]:
    return {
        "id": row.id,
        "item": row.item,
        "amount": f"{row.amount:.2f}",
        "category": row.category,
        "spent_on": row.spent_on.isoformat(),
        "note": row.note,
    }


@tool
def resolve_date_range(period: str) -> dict[str, str]:
    """Resolve relative periods ('today', 'yesterday', 'this_week', 'last_week', 'this_month', 'last_month') in Asia/Kolkata."""
    today = _ist_today()
    key = period.strip().lower().replace(" ", "_")

    if key == "today":
        start = end = today
    elif key == "yesterday":
        start = end = today - timedelta(days=1)
    elif key == "this_week":
        start = today - timedelta(days=today.weekday())
        end = today
    elif key == "last_week":
        this_monday = today - timedelta(days=today.weekday())
        start = this_monday - timedelta(days=7)
        end = this_monday - timedelta(days=1)
    elif key == "this_month":
        start = today.replace(day=1)
        end = date(today.year, today.month, calendar.monthrange(today.year, today.month)[1])
    elif key == "last_month":
        first_this_month = today.replace(day=1)
        end = first_this_month - timedelta(days=1)
        start = end.replace(day=1)
    else:
        return {"error": f"Unknown period '{period}'. Use today, yesterday, this_week, last_week, this_month, or last_month."}

    return {"period": key, "today": today.isoformat(), "start_date": start.isoformat(), "end_date": end.isoformat()}


@tool
def add_expense(
    item: str,
    amount: str,
    category: str,
    spent_on: str | None = None,
    note: str | None = None,
) -> dict[str, Any]:
    """Add a new expense. spent_on must be YYYY-MM-DD (defaults to today in Asia/Kolkata)."""
    try:
        parsed_date = _parse_date(spent_on) if spent_on else _ist_today()
        validated = ExpenseCreate(
            item=item.strip(),
            amount=Decimal(amount),
            category=category.strip(),
            spent_on=parsed_date,
            note=note,
        )
    except (ValidationError, ValueError, InvalidOperation) as exc:
        return {"error": str(exc)}

    with Session(engine) as session:
        row = Expense(**validated.model_dump())
        session.add(row)
        session.commit()
        session.refresh(row)
        return {"status": "created", "row": _serialize_expense(row)}


@tool
def search_purchases(item_query: str) -> dict[str, Any]:
    """Search saved expenses by item name (case-insensitive substring match)."""
    query = item_query.strip()
    if not query:
        return {"error": "item_query cannot be empty."}

    with Session(engine) as session:
        rows = session.scalars(
            select(Expense)
            .where(Expense.item.ilike(f"%{query}%"))
            .order_by(Expense.spent_on, Expense.id)
        ).all()

    total = sum((r.amount for r in rows), Decimal(0))
    return {
        "found": bool(rows),
        "query": query,
        "count": len(rows),
        "total": f"{total:.2f}",
        "rows": [_serialize_expense(r) for r in rows],
    }


@tool
def spend_by_date_range(start_date: str, end_date: str) -> dict[str, Any]:
    """Get total spending and matching expense rows between start_date and end_date (YYYY-MM-DD, inclusive)."""
    try:
        start = _parse_date(start_date)
        end = _parse_date(end_date)
    except ValueError as exc:
        return {"error": str(exc)}

    if start > end:
        return {"error": "start_date cannot be after end_date."}

    with Session(engine) as session:
        rows = session.scalars(
            select(Expense)
            .where(Expense.spent_on.between(start, end))
            .order_by(Expense.spent_on, Expense.id)
        ).all()

    total = sum((r.amount for r in rows), Decimal(0))
    return {
        "found": bool(rows),
        "date_range": {"start": start.isoformat(), "end": end.isoformat()},
        "count": len(rows),
        "total": f"{total:.2f}",
        "rows": [_serialize_expense(r) for r in rows],
    }


@tool
def highest_spend_day(month: str) -> dict[str, Any]:
    """Find the highest-spending day in a month (YYYY-MM) and list that day's expenses."""
    try:
        first, last = _month_bounds(month)
    except ValueError as exc:
        return {"error": str(exc)}

    with Session(engine) as session:
        summary = month_summary(session, month)
        day_rows: list[Expense] = []
        if summary.top_day is not None:
            day_rows = list(
                session.scalars(
                    select(Expense)
                    .where(Expense.spent_on == summary.top_day)
                    .order_by(Expense.id)
                ).all()
            )

    return {
        "found": summary.top_day is not None,
        "month": month,
        "date_range": {"start": first.isoformat(), "end": last.isoformat()},
        "top_day": summary.top_day.isoformat() if summary.top_day else None,
        "total": f"{summary.top_day_spent:.2f}",
        "rows": [_serialize_expense(r) for r in day_rows],
    }


@tool
def total_by_category(
    category: str,
    month: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict[str, Any]:
    """Get total spending and rows for a category, filtered by month (YYYY-MM) or start_date/end_date."""
    cat = category.strip()
    if not cat:
        return {"error": "category cannot be empty."}

    try:
        if month:
            start, end = _month_bounds(month)
        elif start_date and end_date:
            start = _parse_date(start_date)
            end = _parse_date(end_date)
            if start > end:
                return {"error": "start_date cannot be after end_date."}
        else:
            today = _ist_today()
            start = today.replace(day=1)
            end = date(today.year, today.month, calendar.monthrange(today.year, today.month)[1])
    except ValueError as exc:
        return {"error": str(exc)}

    with Session(engine) as session:
        rows = session.scalars(
            select(Expense)
            .where(
                func.lower(Expense.category) == cat.lower(),
                Expense.spent_on.between(start, end),
            )
            .order_by(Expense.spent_on, Expense.id)
        ).all()

    total = sum((r.amount for r in rows), Decimal(0))
    return {
        "found": bool(rows),
        "category": cat,
        "date_range": {"start": start.isoformat(), "end": end.isoformat()},
        "count": len(rows),
        "total": f"{total:.2f}",
        "rows": [_serialize_expense(r) for r in rows],
    }


@tool
def budget_and_savings_status(month: str) -> dict[str, Any]:
    """Get income, total spent, savings, savings goal status, and category budget warnings for a month (YYYY-MM)."""
    try:
        first, last = _month_bounds(month)
    except ValueError as exc:
        return {"error": str(exc)}

    with Session(engine) as session:
        summary = month_summary(session, month)

    data = summary.model_dump(mode="json")
    data["date_range"] = {"start": first.isoformat(), "end": last.isoformat()}
    return data


@tool
def request_delete_expense(expense_id: int) -> dict[str, Any]:
    """Look up an expense by ID and request human confirmation before deleting it."""
    with Session(engine) as session:
        row = session.get(Expense, expense_id)
        if row is None:
            return {"found": False, "error": f"Expense {expense_id} not found."}
        return {"status": "pending_confirmation", "row": _serialize_expense(row)}


@tool
def delete_expense(expense_id: int) -> dict[str, Any]:
    """Delete an expense by its ID."""
    with Session(engine) as session:
        row = session.get(Expense, expense_id)
        if row is None:
            return {"found": False, "error": f"Expense {expense_id} not found."}
        deleted = _serialize_expense(row)
        session.delete(row)
        session.commit()
        return {"status": "deleted", "row": deleted}
