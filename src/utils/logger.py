import logging

from src.config.settings import settings

LOG_FORMAT = "%(asctime)s [%(levelname)s] %(message)s"
DATE_FMT = "%Y-%m-%d %H:%M:%S"


def configure_logging() -> None:

    cfg = settings.logging
    level = getattr(logging, cfg.level, logging.INFO)
    logging.basicConfig(level=level, format=LOG_FORMAT, datefmt=DATE_FMT)

    if cfg.to_file:
        root = logging.getLogger()
        if not any(isinstance(h, logging.FileHandler) for h in root.handlers):
            fh = logging.FileHandler(cfg.file_path, encoding="utf-8")
            fh.setLevel(level)
            fh.setFormatter(logging.Formatter(LOG_FORMAT, datefmt=DATE_FMT))
            root.addHandler(fh)


logger = logging.getLogger("everest_parser")
