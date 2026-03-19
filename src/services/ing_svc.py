import asyncio
from collections.abc import Awaitable, Callable, Iterable

from src.config.settings import settings
from src.database.repository import (
    set_task_state,
    should_skip_full_pipeline_inn,
    should_skip_case_number,
    should_skip_inn,
    upsert_fedresurs,
    upsert_kad,
)
from src.parsers.fed_parser import FedresursResult, parse_fedresurs_for_inn
from src.parsers.kad_parser import KadResult, parse_kad_for_case
from src.utils.logger import logger


async def should_skip_inn_async(inn: str) -> bool:
    """Проверить пропуск ИНН."""

    return await asyncio.to_thread(should_skip_inn, inn)


async def should_skip_case_number_async(case_number: str) -> bool:
    """Проверить пропуск дела."""

    return await asyncio.to_thread(should_skip_case_number, case_number)


async def should_skip_full_pipeline_inn_async(inn: str) -> bool:
    """Проверить, завершен ли full-пайплайн по ИНН."""

    return await asyncio.to_thread(should_skip_full_pipeline_inn, inn)


async def upsert_fedresurs_async(result: FedresursResult) -> None:
    """Создать/обновить fed-данные."""

    await asyncio.to_thread(upsert_fedresurs, result)


async def upsert_kad_async(result: KadResult) -> None:
    """Создать/обновить kad-данные."""

    await asyncio.to_thread(upsert_kad, result)


async def set_task_state_async(
    *,
    entity_type: str,
    entity_id: str,
    status: str,
    last_error: str | None = None,
) -> None:
    """Обновить состояние задачи."""

    await asyncio.to_thread(
        set_task_state,
        entity_type=entity_type,
        entity_id=entity_id,
        status=status,
        last_error=last_error,
    )


async def run_with_limit(
    items: Iterable[str],
    processor: Callable[[str], Awaitable[None]],
    *,
    error_msg_template: str,
    summary_msg_template: str,
) -> None:
    """Запустить обработку элементов."""

    semaphore = asyncio.Semaphore(settings.parser.concurrency_limit)
    failed = 0
    item_list = list(items)

    async def sem_task(item: str) -> None:
        nonlocal failed
        try:
            async with semaphore:
                await processor(item)
        except Exception as exc:
            failed += 1
            logger.exception(error_msg_template, item, exc)

    tasks = [asyncio.create_task(sem_task(item)) for item in item_list]
    await asyncio.gather(*tasks)
    if failed:
        logger.warning(summary_msg_template, failed, len(tasks))


async def run_fed_step_for_inn(
    inn: str, *, skip_if_fed_data_exists: bool = True
) -> FedresursResult | None:
    """Выполнить FED-шаг для ИНН и сохранить состояние."""

    skip = (
        await should_skip_inn_async(inn)
        if skip_if_fed_data_exists
        else await should_skip_full_pipeline_inn_async(inn)
    )
    if skip:
        logger.info("Пропускаю ИНН %s: свежие данные уже есть", inn)
        return None

    await set_task_state_async(entity_type="inn", entity_id=inn, status="in_progress")
    logger.info("Начинаю обработку ИНН %s", inn)
    try:
        fedresurs_result = await parse_fedresurs_for_inn(inn)
        if fedresurs_result is None:
            logger.warning("Нет данных FED для ИНН %s", inn)
            await set_task_state_async(
                entity_type="inn",
                entity_id=inn,
                status="done",
                last_error="no_fedresurs_data",
            )
            return None

        await upsert_fedresurs_async(fedresurs_result)
        return fedresurs_result
    except Exception as exc:
        await set_task_state_async(
            entity_type="inn",
            entity_id=inn,
            status="failed",
            last_error=str(exc),
        )
        raise


async def run_kad_step_for_case(case_number: str) -> KadResult | None:
    """Выполнить KAD-шаг для номера дела и сохранить состояние."""

    if await should_skip_case_number_async(case_number):
        logger.info("Пропускаю дело %s: свежие данные уже есть", case_number)
        return None

    await set_task_state_async(
        entity_type="case",
        entity_id=case_number,
        status="in_progress",
    )
    logger.info("Начинаю парсинг KAD дела %s", case_number)
    try:
        kad_result = await parse_kad_for_case(case_number)
        if kad_result is None:
            logger.warning("Нет данных KAD дела %s", case_number)
            await set_task_state_async(
                entity_type="case",
                entity_id=case_number,
                status="done",
                last_error="no_kad_data",
            )
            return None

        await upsert_kad_async(kad_result)
        await set_task_state_async(
            entity_type="case",
            entity_id=case_number,
            status="done",
        )
        return kad_result
    except Exception as exc:
        await set_task_state_async(
            entity_type="case",
            entity_id=case_number,
            status="failed",
            last_error=str(exc),
        )
        raise
