import asyncio
import random
from collections.abc import Awaitable, Callable
from typing import TypeVar

from src.utils.logger import logger

T = TypeVar("T")


async def async_retry(
    operation: Callable[[], Awaitable[T]],
    *,
    max_attempts: int,
    base_delay_seconds: float,
    backoff_factor: float,
    jitter_fraction: float = 0.1,
) -> T:
    """Выполнить асинхронную операцию с retry и экспоненциальной задержкой."""

    attempt = 1
    delay = base_delay_seconds

    while True:
        try:
            return await operation()
        except Exception as exc:
            if attempt >= max_attempts:
                logger.error(
                    "Достигнут лимит повторных попыток, прекращаю", exc_info=exc
                )
                raise

            jitter = delay * jitter_fraction * random.uniform(-1, 1)
            sleep_for = max(0.0, delay + jitter)

            logger.warning("Повтор #%s через %.2fs: %s", attempt, sleep_for, exc)
            await asyncio.sleep(sleep_for)

            attempt += 1
            delay *= backoff_factor
