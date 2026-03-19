import asyncio
import random
from dataclasses import dataclass
from datetime import date

from playwright.async_api import (
    Error as PlaywrightError,
    Page,
    async_playwright,
)

from src.config.settings import settings
from src.utils.logger import logger
from src.utils.playwright_helpers import human_click, new_browser_context, parse_ru_date
from src.utils.retry import async_retry


@dataclass
class KadResult:
    """Результат парсинга для одного номера дела."""

    case_number: str
    last_date: date | None
    document: str | None
    document_name: str | None


def _split_document_fields(raw_doc: str) -> tuple[str | None, str | None]:
    """Разделить значение на документ и наименование."""

    cleaned = " ".join(raw_doc.replace("[Подписано]", "").split()).strip()
    if not cleaned:
        return None, None
    if " - " in cleaned:
        left, right = cleaned.split(" - ", 1)
        return left.strip() or None, right.strip() or None
    return cleaned, cleaned


async def _activate_case_filter(page: Page, case_number: str) -> None:
    """Ввести номер дела и добавить его в фильтр."""

    search_input = await page.wait_for_selector(
        settings.selectors.kad_case_input_selector,
        timeout=settings.parser.page_timeout_ms,
    )
    await search_input.fill("")
    await search_input.type(case_number, delay=random.randint(35, 85))
    await search_input.dispatch_event("input")
    await search_input.dispatch_event("change")

    try:
        await search_input.press("Enter")
    except PlaywrightError:
        pass
    try:
        await page.click(settings.selectors.kad_add_case_tag_selector, timeout=2_000)
    except PlaywrightError:
        pass


async def _open_first_case_card(page: Page) -> str:
    """Открыть первую найденную карточку дела и вернуть её url."""

    link = page.locator(settings.selectors.kad_first_card_link_selector).first
    await link.wait_for(state="visible", timeout=settings.parser.page_timeout_ms)
    href = await link.get_attribute("href")
    if not href:
        raise RuntimeError("KAD: не удалось получить ссылку на карточку дела")
    if href.startswith("/"):
        href = f"https://kad.arbitr.ru{href}"
    await page.goto(href, wait_until="load", timeout=settings.parser.page_timeout_ms)
    return href


async def _extract_first_ed_item(
    page: Page,
) -> tuple[date | None, str | None, str | None]:
    """Открыть вкладку 'Электронное дело' и извлечь дату, документ, наименование."""

    ed_btn = page.locator(settings.selectors.kad_ed_tab_selector).first
    if await ed_btn.count():
        await human_click(page, settings.selectors.kad_ed_tab_selector)
    else:
        await page.get_by_text("Электронное дело", exact=True).click(
            timeout=settings.parser.page_timeout_ms
        )

    first_item = page.locator(settings.selectors.kad_ed_item_selector).first
    await first_item.wait_for(state="visible", timeout=settings.parser.page_timeout_ms)

    try:
        date_raw = (
            await first_item.locator(
                settings.selectors.kad_ed_item_date_selector
            ).first.inner_text()
        ).strip()
        raw_doc = ""
        raw_name = ""
        doc_loc = first_item.locator(settings.selectors.kad_ed_item_doc_selector).first
        if await doc_loc.count():
            raw_doc = (await doc_loc.inner_text()).strip()
        name_loc = first_item.locator(
            settings.selectors.kad_ed_item_name_selector
        ).first
        if await name_loc.count():
            raw_name = (await name_loc.inner_text()).strip()
    except PlaywrightError as exc:
        logger.warning(
            "KAD: не удалось прочитать данные элемента 'Электронного дела': %s", exc
        )
        return None, None, None

    document, document_name = _split_document_fields(raw_doc)
    if raw_name:
        document_name = " ".join(raw_name.split()) or document_name
    return parse_ru_date(date_raw), document, document_name


async def _parse_single_case(page: Page, case_number: str) -> KadResult | None:
    """Парсинг одного дела, используя текущую страницу."""

    logger.info("KAD: Открываю страницу для дела %s", case_number)
    await page.goto("https://kad.arbitr.ru/", timeout=settings.parser.page_timeout_ms)
    await asyncio.sleep(
        random.uniform(
            settings.parser.min_request_delay_seconds,
            settings.parser.max_request_delay_seconds,
        )
    )

    for attempt in range(1, settings.parser.max_retries + 1):
        try:
            logger.info("KAD: Поиск дела %s", case_number)
            await _activate_case_filter(page, case_number)
            await human_click(page, settings.selectors.kad_search_button_selector)
            break
        except PlaywrightError as exc:
            if attempt >= settings.parser.max_retries:
                raise
            logger.warning(
                "KAD: попытка %s не удалась для %s: %s", attempt, case_number, exc
            )
            await page.wait_for_timeout(700 * attempt + random.randint(150, 400))
            await page.reload(
                wait_until="load", timeout=settings.parser.page_timeout_ms
            )

    logger.info("KAD: Результат поиска для %s", case_number)
    await page.wait_for_selector(
        settings.selectors.kad_first_card_link_selector,
        timeout=settings.parser.page_timeout_ms,
        state="visible",
    )

    try:
        logger.info("KAD: Открываю карточку для %s", case_number)
        await _open_first_case_card(page)
    except (PlaywrightError, RuntimeError):
        logger.warning("KAD: не удалось открыть карточку дела для %s", case_number)
        return None

    logger.info("KAD: Извлекаю данные для %s", case_number)
    last_date_value, document, document_name = await _extract_first_ed_item(page)
    if not last_date_value and not document and not document_name:
        logger.warning("KAD: не найдено данных для %s", case_number)
        return None

    return KadResult(
        case_number=case_number,
        last_date=last_date_value,
        document=document,
        document_name=document_name,
    )


async def parse_kad_for_case(case_number: str) -> KadResult | None:
    """Парсинг для номера дела с retry."""

    async def operation() -> KadResult | None:
        async with async_playwright() as p:
            browser, context = await new_browser_context(
                p, disable_automation_controlled=True
            )
            page = await context.new_page()
            try:
                result = await _parse_single_case(page, case_number)
                return result
            finally:
                await context.close()
                await browser.close()

    try:
        return await async_retry(
            operation,
            max_attempts=settings.parser.max_retries,
            base_delay_seconds=settings.parser.retry_base_delay_seconds,
            backoff_factor=settings.parser.retry_backoff_factor,
        )
    except Exception as exc:
        logger.error("KAD: ошибка парсинга дела %s: %s", case_number, exc)
        return None
