import random
from datetime import date, datetime

from playwright.async_api import Browser, BrowserContext, Page, Playwright

from src.config.settings import settings


def parse_ru_date(raw: str) -> date | None:
    """Распарсить дату, при ошибке вернуть None."""

    value = raw.strip()
    for fmt in ("%d.%m.%Y", "%d.%m.%y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    return None


def pick_user_agent() -> str:
    """Выбрать user-agent."""

    user_agents = [
        (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/122.0.0.0 Safari/537.36"
        ),
        (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 13_4_0) "
            "AppleWebKit/605.1.15 (KHTML, like Gecko) "
            "Version/16.5 Safari/605.1.15"
        ),
        (
            "Mozilla/5.0 (X11; Linux x86_64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
    ]
    return random.choice(user_agents)


async def new_browser_context(
    p: Playwright,
    *,
    disable_automation_controlled: bool = False,
) -> tuple[Browser, BrowserContext]:
    """Создать браузер и контекст с общими настройками."""

    args = []
    if disable_automation_controlled:
        args.append("--disable-blink-features=AutomationControlled")

    browser = await p.chromium.launch(
        headless=settings.parser.headless,
        slow_mo=settings.parser.slow_mo_ms,
        args=args or None,
    )

    context_kwargs = {
        "user_agent": pick_user_agent(),
        "locale": "ru-RU",
        "timezone_id": "Europe/Moscow",
        "viewport": {"width": 1366, "height": 768},
    }
    if settings.parser.proxy_server:
        context_kwargs["proxy"] = {"server": settings.parser.proxy_server}

    context = await browser.new_context(**context_kwargs)
    return browser, context


async def human_click(page: Page, selector: str) -> None:
    """Клик по элементу мышкой для устойчивости."""

    loc = page.locator(selector).first
    await loc.wait_for(state="visible", timeout=settings.parser.page_timeout_ms)
    box = await loc.bounding_box()
    if box:
        x = box["x"] + box["width"] * (0.45 + random.random() * 0.1)
        y = box["y"] + box["height"] * (0.45 + random.random() * 0.1)
        await page.mouse.move(x, y, steps=random.randint(12, 24))
        await page.wait_for_timeout(random.randint(90, 240))
        await page.mouse.click(x, y, delay=random.randint(30, 90))
    else:
        await loc.click(timeout=settings.parser.page_timeout_ms)
