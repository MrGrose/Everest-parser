import asyncio

from src.config.settings import settings
from src.services.fed_svc import run_fedresurs_only_ingestion
from src.services.full_svc import run_ingestion
from src.services.kad_svc import run_kad_ingestion
from src.utils.file_reader import read_case_numbers_from_dir, read_inn_from_dir
from src.utils.logger import configure_logging, logger


async def main_async() -> None:

    logger.info("Запуск парсера")
    app = settings.app

    try:
        if app.fedresurs_only:
            inns = read_inn_from_dir(app.data_fed_dir)
            if not inns:
                logger.warning("Не удалось загрузить ИНН из %s", app.data_fed_dir)
                return
            await run_fedresurs_only_ingestion(inns)
            logger.info("Обработка завершена, ИНН: %d", len(inns))
            return

        if app.kad_only:
            case_numbers = read_case_numbers_from_dir(app.data_kad_dir)
            if not case_numbers:
                logger.warning(
                    "Не удалось загрузить номера дел из %s", app.data_kad_dir
                )
                return
            await run_kad_ingestion(case_numbers)
            logger.info("Обработка завершена, дел: %d", len(case_numbers))
            return

        inns = read_inn_from_dir(app.data_fed_dir)
        if not inns:
            logger.warning("Не удалось загрузить ИНН из %s", app.data_fed_dir)
            return

        await run_ingestion(inns)

        logger.info("Обработка завершена, ИНН: %d", len(inns))
    except Exception:
        logger.exception("Ошибка при обработке")


def main() -> None:
    configure_logging()
    asyncio.run(main_async())


if __name__ == "__main__":
    main()
