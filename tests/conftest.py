from pathlib import Path
import sys


def _add_project_root_to_import_path() -> None:
    """Добавляет корень проекта в sys.path для импорта модуля src."""
    project_root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(project_root))


_add_project_root_to_import_path()
