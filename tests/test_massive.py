import asyncio
from pathlib import Path

from openpyxl import Workbook

from src.config.settings import settings
from src.main import main_async
from src.utils.file_reader import read_inn_excel


def _create_inn_excel_file(target_path: Path, total: int = 120) -> None:
    """Создает временный Excel-файл с 100+ ИНН для тестового прогона."""

    workbook = Workbook()
    sheet = workbook.active
    if sheet is None:
        raise RuntimeError("Не удалось получить активный лист Excel")
    sheet.title = "Sheet1"
    sheet.append(["ИНН"])
    for idx in range(total):
        sheet.append([f"770000000{idx:03d}"])
    workbook.save(target_path)
    workbook.close()


def test_main_async_handles(monkeypatch, caplog, tmp_path) -> None:
    """Проверяет успешный прогон main_async на наборе 100+ ИНН."""

    generated_input = tmp_path / "100_inn.xlsx"
    _create_inn_excel_file(generated_input, total=120)

    inns = read_inn_excel(str(generated_input))
    assert len(inns) >= 100, "Тестовый файл должен содержать минимум 100 ИНН"

    captured: dict[str, int] = {"processed": 0}

    async def fake_run_ingestion(input_inns: list[str]) -> None:
        """Фиксирует объем входа без обращения к внешним сайтам."""
        captured["processed"] = len(input_inns)

    monkeypatch.setattr(settings.app, "data_fed_dir", str(tmp_path))
    monkeypatch.setattr(settings.app, "fedresurs_only", False)
    monkeypatch.setattr(settings.app, "kad_only", False)
    monkeypatch.setattr("src.main.run_ingestion", fake_run_ingestion)
    caplog.set_level("INFO")

    asyncio.run(main_async())

    assert captured["processed"] >= 100
    assert not any(
        record.levelname in {"ERROR", "CRITICAL"} for record in caplog.records
    ), "В логах есть критические ошибки"
