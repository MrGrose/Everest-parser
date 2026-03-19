from collections.abc import Iterable

from src.database.repository import init_db_schema
from src.services.ing_svc import (
    run_fed_step_for_inn,
    run_with_limit,
    set_task_state_async,
)
from src.utils.logger import logger


async def process_single_inn_fedresurs_only(inn: str) -> None:
    """Обработать один ИНН."""

    fedresurs_result = await run_fed_step_for_inn(inn)
    if fedresurs_result is not None:
        await set_task_state_async(
            entity_type="inn",
            entity_id=inn,
            status="done",
        )
        logger.info("Обработано ИНН %s", inn)


async def run_fedresurs_only_ingestion(inns: Iterable[str]) -> None:
    """Запуск обработки для списка ИНН."""

    init_db_schema()
    await run_with_limit(
        inns,
        process_single_inn_fedresurs_only,
        error_msg_template="Ошибка обработки ИНН %s: %s",
        summary_msg_template="Обработка Fedresurs завершена с ошибками: %d/%d",
    )
