from datetime import date, datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import (
    IntegrityError,
)

from src.database.db_session import db_session
from src.database.engine import engine
from src.models.bankruptcy import (
    Base,
    FedresursData,
    KadData,
    ParseTaskState,
)
from src.parsers.fed_parser import FedresursResult
from src.parsers.kad_parser import KadResult
from src.utils.logger import logger


def _now_utc() -> datetime:
    """Текущее время в UTC."""

    return datetime.now(timezone.utc)


def _today_utc() -> date:
    """Текущая дата в UTC."""

    return _now_utc().date()


def init_db_schema() -> None:
    """Создать таблицы БД, если они отсутствуют."""

    Base.metadata.create_all(bind=engine)


def should_skip_inn(inn: str) -> bool:
    """Проверить, есть ли на сегодня свежие данные по ИНН."""

    today = _today_utc()
    with db_session() as session:
        existing = session.scalars(
            select(FedresursData).where(
                FedresursData.inn == inn,
                FedresursData.parsed_day == today,
            )
        ).one_or_none()
        if existing is not None:
            return True

        state_done = session.scalars(
            select(ParseTaskState).where(
                ParseTaskState.entity_type == "inn",
                ParseTaskState.entity_id == inn,
                ParseTaskState.run_day == today,
                ParseTaskState.status == "done",
            )
        ).one_or_none()
        return state_done is not None


def should_skip_full_pipeline_inn(inn: str) -> bool:
    """Проверить, завершен ли full-пайплайн для ИНН за сегодня."""

    today = _today_utc()
    with db_session() as session:
        state_done = session.scalars(
            select(ParseTaskState).where(
                ParseTaskState.entity_type == "inn",
                ParseTaskState.entity_id == inn,
                ParseTaskState.run_day == today,
                ParseTaskState.status == "done",
            )
        ).one_or_none()
        return state_done is not None


def upsert_fedresurs(result: FedresursResult) -> None:
    """Создать или обновить запись для ИНН."""

    with db_session() as session:
        now = _now_utc()
        today = now.date()
        try:
            existing = session.scalars(
                select(FedresursData).where(
                    FedresursData.inn == result.inn,
                    FedresursData.parsed_day == today,
                )
            ).one_or_none()
            if existing:
                existing.case_number = result.case_number
                existing.last_date = result.last_date
                existing.parsed_day = today
                existing.parsed_at = now
            else:
                session.add(
                    FedresursData(
                        inn=result.inn,
                        case_number=result.case_number,
                        last_date=result.last_date,
                        parsed_day=today,
                        parsed_at=now,
                    )
                )
        except IntegrityError:
            session.rollback()
            logger.warning(
                "Ошибка целостности при upsert fedresurs-данных для ИНН %s",
                result.inn,
            )


def upsert_kad(result: KadResult) -> None:
    """Создать или обновить запись для номера дела."""

    with db_session() as session:
        now = _now_utc()
        today = now.date()
        try:
            existing = session.scalars(
                select(KadData).where(
                    KadData.case_number == result.case_number,
                    KadData.parsed_day == today,
                )
            ).one_or_none()
            if existing:
                existing.last_date = result.last_date
                existing.document = result.document
                existing.document_name = result.document_name
                existing.parsed_day = today
                existing.parsed_at = now
            else:
                session.add(
                    KadData(
                        case_number=result.case_number,
                        last_date=result.last_date,
                        document=result.document,
                        document_name=result.document_name,
                        parsed_day=today,
                        parsed_at=now,
                    )
                )
        except IntegrityError:
            session.rollback()
            logger.warning(
                "Ошибка целостности при upsert kad-данных для дела %s",
                result.case_number,
            )


def set_task_state(
    *,
    entity_type: str,
    entity_id: str,
    status: str,
    last_error: str | None = None,
) -> None:
    """Обновить состояние задачи для докачки."""

    today = _today_utc()
    now = _now_utc()
    with db_session() as session:
        existing = session.scalars(
            select(ParseTaskState).where(
                ParseTaskState.entity_type == entity_type,
                ParseTaskState.entity_id == entity_id,
                ParseTaskState.run_day == today,
            )
        ).one_or_none()
        if existing:
            existing.status = status
            existing.last_error = last_error
            existing.updated_at = now
            if status == "in_progress":
                existing.attempts += 1
        else:
            session.add(
                ParseTaskState(
                    entity_type=entity_type,
                    entity_id=entity_id,
                    run_day=today,
                    status=status,
                    attempts=1 if status == "in_progress" else 0,
                    last_error=last_error,
                    updated_at=now,
                )
            )


def should_skip_case_number(case_number: str) -> bool:
    """Проверить, есть ли на сегодня свежие данные по номеру дела."""

    today = _today_utc()
    with db_session() as session:
        existing = session.scalars(
            select(KadData).where(
                KadData.case_number == case_number,
                KadData.parsed_day == today,
            )
        ).one_or_none()
        if existing is not None:
            return True
        state_done = session.scalars(
            select(ParseTaskState).where(
                ParseTaskState.entity_type == "case",
                ParseTaskState.entity_id == case_number,
                ParseTaskState.run_day == today,
                ParseTaskState.status == "done",
            )
        ).one_or_none()
        return state_done is not None
