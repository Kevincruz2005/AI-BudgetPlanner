from datetime import date
from decimal import Decimal
from sqlalchemy import  Numeric
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
class Base(DeclarativeBase):
    pass

class Expense(Base):
    __tablename__="expenses"
    id: Mapped[int]=mapped_column(primary_key=True)
    item: Mapped[str]
    amount: Mapped[Decimal]=mapped_column(Numeric(12,2))
    category: Mapped[str]
    spent_on: Mapped[date]
    note: Mapped[str|None]
