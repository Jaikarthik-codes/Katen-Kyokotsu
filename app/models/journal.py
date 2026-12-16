from datetime import date
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, Numeric, SmallInteger, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, Timestamps, UUIDPk


class JournalEntry(UUIDPk, Timestamps, Base):
    __tablename__ = "journal_entries"
    __table_args__ = (
        CheckConstraint("mood BETWEEN 1 AND 5", name="ck_journal_entries_mood"),
        CheckConstraint("energy BETWEEN 1 AND 5", name="ck_journal_entries_energy"),
    )

    date: Mapped[date] = mapped_column(Date, unique=True)
    mood: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    energy: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    sleep_hours: Mapped[Decimal | None] = mapped_column(Numeric(3, 1), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
