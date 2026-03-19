from collections.abc import Iterable

from src.database.repository import init_db_schema
from src.services.ing_svc import (
    run_fed_step_for_inn,
    run_kad_step_for_case,
    run_with_limit,
    set_task_state_async,
)
from src.utils.logger import logger


async def process_single_inn(inn: str) -> None:
    """Обработать один ИНН, сохранить результаты."""

    fedresurs_result = await run_fed_step_for_inn(inn, skip_if_fed_data_exists=False)
    if fedresurs_result is None:
        return

    if not fedresurs_result.case_number:
        logger.warning("Для ИНН %s не найден номер дела, пропускаю парсинг КАД", inn)
        await set_task_state_async(
            entity_type="inn",
            entity_id=inn,
            status="done",
            last_error="no_case_number",
        )
        return

    logger.info(
        "Начинаю парсинг КАД для дела %s (ИНН %s)",
        fedresurs_result.case_number,
        inn,
    )
    kad_result = await run_kad_step_for_case(fedresurs_result.case_number)
    if kad_result is None:
        await set_task_state_async(
            entity_type="inn",
            entity_id=inn,
            status="done",
            last_error="no_kad_data",
        )
        return

    await set_task_state_async(
        entity_type="inn",
        entity_id=inn,
        status="done",
    )
    logger.info(
        "Обработано: ИНН %s -> дело %s",
        inn,
        fedresurs_result.case_number,
    )


async def run_ingestion(inns: Iterable[str]) -> None:
    """Запустить пайплайн обработки для списка ИНН."""

    init_db_schema()
    await run_with_limit(
        inns,
        process_single_inn,
        error_msg_template="Ошибка обработки ИНН %s: %s",
        summary_msg_template="Обработка завершена с ошибками: %d/%d",
    )
