from pathlib import Path

from src.utils.logger import logger


def get_sheet_and_column_index(workbook, column_name: str):
    """Вернуть активный лист и индекс требуемой колонки."""

    sheet = workbook.active
    if sheet is None:
        raise ValueError("В книге отсутствует активный лист")
    header_row = next(sheet.iter_rows(min_row=1, max_row=1, values_only=True))
    try:
        column_index = header_row.index(column_name)
    except ValueError as exc:
        msg = f"Колонка '{column_name}' не найдена в заголовке Excel"
        raise ValueError(msg) from exc
    return sheet, column_index


def xlsx_files_in_dir(directory: str) -> list[Path]:
    """Найти все xlsx-файлы в директории."""

    dir_path = Path(directory)
    if not dir_path.exists() or not dir_path.is_dir():
        logger.warning("Директория с файлами не найдена: %s", directory)
        return []
    return sorted(
        p
        for p in dir_path.iterdir()
        if p.is_file() and p.suffix.lower() == ".xlsx"
    )
