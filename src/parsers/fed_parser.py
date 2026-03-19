import asyncio
import random
import re
from dataclasses import dataclass
from datetime import date

from playwright.async_api import (ElementHandle, Page, async_playwright,
                                  Error as PlaywrightError,
                                  TimeoutError as PlaywrightTimeoutError)

from src.config.settings import settings
from src.utils.logger import logger
from src.utils.playwright_helpers import (human_click, new_browser_context,
                                          parse_ru_date)
from src.utils.retry import async_retry


@dataclass
class FedresursResult:
    """Результат парсинга для одного ИНН."""

    inn: str
    case_number: str | None
    last_date: date | None


async def _human_type(el: ElementHandle, text: str) -> None:
    """Набор текста с задержкой по символам (имитация)."""

    await el.fill("")
    await el.type(text, delay=random.randint(35, 85))


async def _maybe_detect_block(page: Page) -> bool:
    """Попытаться распознать антибот/капчу."""

    url = (page.url or "").lower()
    if "qrator" in url or "captcha" in url or "check" in url:
        return True

    try:
        title = (await page.title()).lower()
        if "captcha" in title or "провер" in title:
            return True
    except Exception:
        pass

    try:
        body = (await page.inner_text("body")).lower()
        tokens = ("qrator", "captcha", "провер", "подтверд", "робот")
        return any(t in body for t in tokens)
    except Exception:
        return False


async def _wait_qrator_or_search_ready(page: Page, *, timeout_ms: int) -> None:
    """Появления куки qrator или готовности ui поиска."""

    deadline = asyncio.get_running_loop().time() + (timeout_ms / 1000.0)
    candidate_selectors = settings.selectors.fedresurs_search_input_selectors
    while True:
        try:
            cookies = await page.context.cookies()
            if any(c.get("name", "").startswith("qrator") for c in cookies):
                return
        except Exception:
            pass

        for selector in candidate_selectors:
            try:
                loc = page.locator(selector).first
                if await loc.count():
                    return
            except Exception:
                continue

        if asyncio.get_running_loop().time() >= deadline:
            return

        await asyncio.sleep(1.0)


async def _prime_fedresurs_session(page: Page) -> None:
    """Открыть главную и дождаться завершения проверки."""

    await page.goto(
        "https://fedresurs.ru/",
        timeout=settings.parser.page_timeout_ms,
        wait_until="load",
    )
    await _wait_qrator_or_search_ready(
        page, timeout_ms=min(120_000, settings.parser.page_timeout_ms)
    )


async def _open_entities(page: Page) -> None:
    """Открыть страницу поиска."""

    await page.goto(
        "https://fedresurs.ru/entities",
        timeout=settings.parser.page_timeout_ms,
        wait_until="load",
    )
    await asyncio.sleep(
        random.uniform(
            settings.parser.min_request_delay_seconds,
            settings.parser.max_request_delay_seconds,
        )
    )


async def _wait_for_any_selector(
    page: Page, selectors: list[str], timeout: int
) -> ElementHandle | None:
    """Возвращает первый найденный элемент из списка селекторов (wait_for_selector)."""
    for selector in selectors:
        try:
            el = await page.wait_for_selector(selector, timeout=timeout)
            if el:
                return el
        except PlaywrightTimeoutError:
            continue
    return None


async def _query_any_selector(
    page: Page, selectors: list[str]
) -> ElementHandle | None:
    """Возвращает первый найденный элемент из списка селекторов (query_selector)."""
    for selector in selectors:
        try:
            el = await page.query_selector(selector)
            if el:
                return el
        except PlaywrightError:
            continue
    return None


async def _fill_search_input(page: Page, inn: str) -> ElementHandle | None:
    """Навигация на страницу поиска, заполнение поля ИНН. Возвращает элемент поля или None."""
    await _prime_fedresurs_session(page)
    await _open_entities(page)

    try:
        await page.wait_for_selector(
            'input[formcontrolname="searchString"]', timeout=10_000
        )
    except PlaywrightError:
        if await _maybe_detect_block(page):
            logger.warning("FED: Похоже на блокировку перед поиском ИНН %s", inn)
            raise RuntimeError("FED: обнаружена антибот-защита")
        logger.warning(
            "FED: Поле поиска не найдено за 10s для ИНН %s, продолжаю с запасными селекторами",
            inn,
        )

    search_input = await _wait_for_any_selector(
        page,
        settings.selectors.fedresurs_search_input_selectors,
        settings.parser.page_timeout_ms,
    )
    if not search_input:
        logger.warning("FED: Не найдено поле поиска для ИНН %s", inn)
        return None

    logger.info("FED: Заполняю поле ИНН %s", inn)
    await _human_type(search_input, inn)
    await search_input.dispatch_event("input")
    await search_input.dispatch_event("change")
    await page.wait_for_timeout(500)

    try:
        await search_input.press("ArrowDown")
    except PlaywrightError:
        pass

    return search_input


async def _submit_search(page: Page, search_input: ElementHandle) -> None:
    """Кликает по кнопке поиска или нажимает Enter."""
    search_button = await _wait_for_any_selector(
        page, settings.selectors.fedresurs_search_button_selectors, 5_000
    )
    if search_button:
        try:
            await search_button.click(force=True)
        except PlaywrightError:
            await human_click(page, "button.el-button")
    else:
        await search_input.press("Enter")


async def _open_result_details(page: Page, inn: str) -> bool:
    """Кликает по первому результату поиска и открывает вкладку банкротства. Возвращает False при неудаче."""
    try:
        logger.info("FED: Жду информацию по ИНН %s", inn)
        await page.wait_for_selector(
            settings.selectors.fedresurs_all_info_link_selectors[0], timeout=15_000
        )
    except PlaywrightTimeoutError:
        await page.wait_for_timeout(3_000)

    info_link = await _query_any_selector(
        page, settings.selectors.fedresurs_all_info_link_selectors
    )
    if not info_link:
        return False

    await info_link.click()
    await page.wait_for_timeout(3_000)

    try:
        logger.info("FED: Открываю вкладку 'Сведения о банкротстве' для ИНН %s", inn)
        await page.click(
            settings.selectors.fedresurs_bankruptcy_tab_selector,
            timeout=settings.parser.page_timeout_ms,
        )
    except PlaywrightError:
        logger.warning(
            "FED: Вкладка 'Сведения о банкротстве' не найдена для ИНН %s", inn
        )
        return False

    return True


async def _extract_bankruptcy_data(page: Page, inn: str) -> tuple[str, str]:
    """Извлекает номер дела и дату последнего события. При неудаче парсит текст страницы через regex."""
    case_selectors = [
        ".case-number",
        '[data-test-id="bankruptcy-case-number"]',
        "text=Номер дела",
    ]
    date_selectors = [
        ".date-last",
        '[data-test-id="bankruptcy-last-date"]',
        "text=Дата последнего события",
    ]

    case_element = await _query_any_selector(page, case_selectors)
    date_element = await _query_any_selector(page, date_selectors)

    if case_element and date_element:
        case_number_raw = (await case_element.text_content()) or ""
        last_date_raw = (await date_element.text_content()) or ""
        return case_number_raw, last_date_raw

    try:
        body_text = await page.inner_text("body")
    except PlaywrightError as exc:
        logger.warning(
            "FED: Не удалось прочитать текст страницы для ИНН %s: %s", inn, exc
        )
        return "", ""

    case_match = re.search(r"[АA]\d{1,3}-\d+/\d{4}", body_text)
    case_number_raw = case_match.group(0) if case_match else ""

    last_date_raw = ""
    if case_number_raw:
        idx = body_text.find(case_number_raw)
        if idx != -1:
            window = body_text[idx : idx + 1500]
            dates = re.findall(r"\d{2}\.\d{2}\.\d{4}", window)
            parsed_ok = [d for d in (parse_ru_date(d) for d in dates) if d is not None]
            if parsed_ok:
                last_date_raw = max(parsed_ok).strftime("%d.%m.%Y")
    else:
        date_match = re.search(r"\d{2}\.\d{2}\.\d{4}", body_text)
        last_date_raw = date_match.group(0) if date_match else ""

    return case_number_raw, last_date_raw


async def _parse_single_inn(page: Page, inn: str) -> FedresursResult | None:
    """Оркестратор парсинга одного ИНН: поиск -> переход -> извлечение данных."""
    logger.info("FED: Открываю ИНН %s", inn)

    search_input = await _fill_search_input(page, inn)
    if not search_input:
        return None

    logger.info("FED: Поиск по ИНН %s", inn)
    await _submit_search(page, search_input)

    if not await _open_result_details(page, inn):
        return None

    case_number_raw, last_date_raw = await _extract_bankruptcy_data(page, inn)

    case_number = case_number_raw.strip() or None
    parsed_date = parse_ru_date(last_date_raw) if last_date_raw else None

    if not case_number and not parsed_date:
        logger.warning("FED: Не удалось извлечь номер дела/дату для ИНН %s", inn)
        return None

    if case_number:
        logger.info("FED: Обработка ИНН %s завершена: %s", inn, case_number)
    return FedresursResult(inn=inn, case_number=case_number, last_date=parsed_date)


async def parse_fedresurs_for_inn(inn: str) -> FedresursResult | None:
    """Парсинг одного ИНН с retry и антибан-поведением."""

    logger.info("FED: Обработка ИНН %s", inn)

    async def operation() -> FedresursResult | None:
        async with async_playwright() as p:
            browser, context = await new_browser_context(p)
            page = await context.new_page()
            try:
                result = await _parse_single_inn(page, inn)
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
        logger.error("FED: Ошибка парсинга ИНН %s: %s", inn, exc)
        return None