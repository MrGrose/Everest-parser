from collections.abc import Iterable

from src.database.repository import init_db_schema
from src.services.ing_svc import (
    run_kad_step_for_case,
    run_with_limit,
)
from src.utils.logger import logger


async def process_single_case_number(case_number: str) -> None:
    """Обработать один номер дела, сохранить результаты."""

    kad_result = await run_kad_step_for_case(case_number)
    if kad_result is not None:
        logger.info("Обработано дело %s", case_number)


async def run_kad_ingestion(case_numbers: Iterable[str]) -> None:
    """Запуск обработки для списка номеров дел."""

    init_db_schema()
    await run_with_limit(
        case_numbers,
        process_single_case_number,
        error_msg_template="Ошибка обработки дела %s: %s",
        summary_msg_template="Обработка KAD завершена с ошибками: %d/%d",
    )
