from datetime import date, datetime, timezone

from sqlalchemy import Date, DateTime, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class FedresursData(Base):
    __tablename__ = "fedresurs_data"
    __table_args__ = (
        UniqueConstraint("inn", "parsed_day", name="uq_fedresurs_inn_day"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    inn: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    case_number: Mapped[str | None] = mapped_column(String(128), nullable=True)
    last_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    parsed_day: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    parsed_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )


class KadData(Base):
    __tablename__ = "kad_data"
    __table_args__ = (
        UniqueConstraint("case_number", "parsed_day", name="uq_kad_case_day"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    case_number: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    last_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    document: Mapped[str | None] = mapped_column(Text, nullable=True)
    document_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    parsed_day: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    parsed_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )


class ParseTaskState(Base):
    __tablename__ = "parse_task_state"
    __table_args__ = (
        UniqueConstraint(
            "entity_type", "entity_id", "run_day", name="uq_task_state_entity_day"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entity_type: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    entity_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    run_day: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )
