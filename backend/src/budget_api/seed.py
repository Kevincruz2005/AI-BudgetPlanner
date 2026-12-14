from datetime import date
from decimal import Decimal

from sqlalchemy import delete
from sqlalchemy.orm import Session

from budget_api.db import engine
from budget_api.models import Base, Budget, Expense, MonthPlan

EXPENSES=[
    ("Rent", "18000", "Housing", "2026-09-02"),
    ("Groceries", "2800", "Food", "2026-09-06"),
    ("Movie tickets", "700", "Entertainment", "2026-09-13"),
    ("Petrol", "1500", "Travel", "2026-09-18"),
    ("Lunch with friends", "950", "Food", "2026-09-21"),
    ("Electricity bill", "2100", "Utilities", "2026-09-25"),
    ("Rent", "18000", "Housing", "2026-10-02"),
    ("Groceries", "3050", "Food", "2026-10-04"),
    ("Internet bill", "799", "Utilities", "2026-10-10"),
    ("Festival shopping", "4500", "Shopping", "2026-10-17"),
    ("Train ticket", "1200", "Travel", "2026-10-24"),
    ("Electricity bill", "2250", "Utilities", "2026-10-27"),
    ("Rent", "18000", "Housing", "2026-11-02"),
    ("Groceries", "3200", "Food", "2026-11-05"),
    ("iPhone", "79900", "Electronics", "2026-11-14"),
    ("Dinner", "1450", "Food", "2026-11-14"),
    ("Cab", "600", "Travel", "2026-11-20"),
    ("Electricity bill", "2350", "Utilities", "2026-11-27"),
]
PLANS = [
        ("2026-09", "150000", "40000"),
        ("2026-10", "150000", "40000"),
        ("2026-11", "150000", "40000"),
]

BUDGETS = [
        ("2026-11", "Housing", "20000"),
        ("2026-11", "Food", "6000"),
        ("2026-11", "Electronics", "50000"),
        ("2026-11", "Travel", "2000"),
        ("2026-11", "Utilities", "2500"),
]

def main() -> None:
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        for table in (Expense,MonthPlan,Budget):
            session.execute(delete(table))
        for item, amount, category, spent_on in EXPENSES:
            session.add(
                Expense(
                    item=item,
                    amount=Decimal(amount),
                    category=category,
                    spent_on=date.fromisoformat(spent_on),
                )
            )
        for month, income, goal in PLANS:
            session.add(MonthPlan(month=month,income=Decimal(income),savings_goal=Decimal(goal)))
        for month, category, amount in BUDGETS:
            session.add(Budget(month=month, category=category,amount=Decimal(amount)))
        session.commit()
    print(f"Seeded {len(EXPENSES)} expenses")

if __name__=="__main__":
    main()
