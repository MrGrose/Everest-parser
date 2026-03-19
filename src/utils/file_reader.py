from openpyxl import load_workbook
from pydantic import BaseModel, ValidationError, field_validator

from src.utils.excel_common import (
    get_sheet_and_column_index,
    xlsx_files_in_dir,
)
from src.utils.logger import logger


class InnRow(BaseModel):
    """Провалидированная строка с одним ИНН."""

    inn: str

    @field_validator("inn")
    @classmethod
    def normalize_inn(cls, value: str) -> str:
        cleaned = "".join(v for v in str(value) if v.isdigit())
        if not cleaned:
            raise ValueError("ИНН пустой после нормализации")
        return cleaned


class CaseNumberRow(BaseModel):
    """Провалидированная строка с одним номером дела."""

    case_number: str

    @field_validator("case_number")
    @classmethod
    def normalize_case_number(cls, value: str) -> str:
        cleaned = " ".join(str(value).strip().split())
        if not cleaned:
            raise ValueError("Номер дела пустой после нормализации")
        return cleaned


def read_inn_excel(path: str, column_name: str = "ИНН") -> list[str]:
    """Прочитать ИНН из Excel и провалидировать."""

    workbook = load_workbook(filename=path, read_only=True)
    try:
        sheet, column_index = get_sheet_and_column_index(workbook, column_name)

        inns = []
        for row in sheet.iter_rows(min_row=2, values_only=True):
            raw_value = row[column_index]
            if raw_value is None:
                continue
            try:
                inn_row = InnRow(inn=str(raw_value))
            except ValidationError as exc:
                logger.warning("Пропускаю строку с ИНН %r: %s", raw_value, exc)
                continue
            inns.append(inn_row.inn)
    finally:
        workbook.close()

    return inns


def read_inn_from_dir(directory: str, column_name: str = "ИНН") -> list[str]:
    """Прочитать ИНН из всех xlsx-файлов в директории."""

    inns = []
    files = xlsx_files_in_dir(directory)
    if not files:
        logger.warning("В директории %s нет xlsx-файлов с ИНН", directory)
        return inns

    for file_path in files:
        try:
            inns.extend(read_inn_excel(str(file_path), column_name=column_name))
        except Exception as exc:
            logger.warning(
                "Не удалось прочитать ИНН из %s: %s",
                file_path,
                exc,
            )
            continue
    return inns


def read_case_numbers_excel(
    path: str, column_name: str = "№ дела"
) -> list[str]:
    """Прочитать список номеров дел из Excel и провалидировать."""

    workbook = load_workbook(filename=path, read_only=True)
    try:
        sheet, column_index = get_sheet_and_column_index(workbook, column_name)

        case_numbers = []
        for row in sheet.iter_rows(min_row=2, values_only=True):
            raw_value = row[column_index]
            if raw_value is None:
                continue
            try:
                case_row = CaseNumberRow(case_number=str(raw_value))
            except ValidationError as exc:
                logger.warning(
                    "Пропускаю некорректную строку с номером дела %r: %s",
                    raw_value,
                    exc,
                )
                continue
            case_numbers.append(case_row.case_number)
    finally:
        workbook.close()

    return case_numbers


def read_case_numbers_from_dir(
    directory: str, column_name: str = "№ дела"
) -> list[str]:
    """Прочитать номера дел из всех xlsx-файлов в директории."""

    case_numbers = []
    files = xlsx_files_in_dir(directory)
    if not files:
        logger.warning(
            "В директории %s нет xlsx-файлов с номерами дел",
            directory,
        )
        return case_numbers

    for file_path in files:
        try:
            case_numbers.extend(
                read_case_numbers_excel(str(file_path), column_name=column_name)
            )
        except Exception as exc:
            logger.warning(
                "Не удалось прочитать номера дел из %s: %s",
                file_path,
                exc,
            )
            continue
    return case_numbers
