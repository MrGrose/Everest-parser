from pydantic import BaseModel, Field, ValidationInfo, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_CONFIG = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


class DatabaseSettings(BaseSettings):
    """Настройки подключения к БД."""

    model_config = ENV_CONFIG

    url: str = Field(
        default="postgresql://user:pass@db:5432/bankruptcy",
        alias="DATABASE_URL",
    )


class ParserSettings(BaseSettings):
    """Настройки поведения парсера."""

    model_config = ENV_CONFIG

    max_retries: int = Field(default=3, alias="PARSER_MAX_RETRIES")
    retry_base_delay_seconds: float = Field(default=1.0, alias="PARSER_RETRY_BASE_DELAY")
    retry_backoff_factor: float = Field(default=2.0, alias="PARSER_RETRY_BACKOFF_FACTOR")
    min_request_delay_seconds: float = Field(default=2.0, alias="PARSER_MIN_DELAY")
    max_request_delay_seconds: float = Field(default=5.0, alias="PARSER_MAX_DELAY")
    concurrency_limit: int = Field(default=1, alias="PARSER_CONCURRENCY")
    page_timeout_ms: int = Field(default=60000, alias="PARSER_PAGE_TIMEOUT_MS")
    slow_mo_ms: int = Field(default=250, alias="PARSER_SLOW_MO_MS")
    headless: bool = Field(default=True, alias="PLAYWRIGHT_HEADLESS")
    proxy_server: str = Field(default="", alias="PROXY_SERVER")

    @field_validator("proxy_server")
    @classmethod
    def normalize_proxy_server(cls, value: str) -> str:
        return value.strip()


class SelectorSettings(BaseModel):
    """Селекторы UI для парсеров."""

    fedresurs_search_input_selectors: tuple[str, ...] = (
        'input[formcontrolname="searchString"]',
        "input.d-el-search-input",
        'input[name="query"]',
        'input[placeholder*="ИНН"]',
        'input[placeholder*="Поиск"]',
        'input[type="search"]',
    )
    fedresurs_search_button_selectors: tuple[str, ...] = ("button.el-button",)
    fedresurs_all_info_link_selectors: tuple[str, ...] = (
        'a:has-text("Вся информация")',
        "a.info_position",
    )
    fedresurs_bankruptcy_tab_selector: str = "text=Сведения о банкротстве"

    kad_case_input_selector: str = '#sug-cases input[type="text"]'
    kad_add_case_tag_selector: str = "#sug-cases .b-icon.add"
    kad_search_button_selector: str = "#b-form-submit button"
    kad_first_card_link_selector: str = 'a[href*="/Card/"]'
    kad_ed_tab_selector: str = (
        ".b-case-chrono-button.js-case-chrono-button--ed, .js-case-chrono-button--ed"
    )
    kad_ed_item_selector: str = (
        "#chrono_ed_content .b-case-chrono-ed-item, .b-case-chrono-ed-item"
    )
    kad_ed_item_date_selector: str = ".b-case-chrono-ed-item-date"
    kad_ed_item_doc_selector: str = "a.b-case-chrono-ed-item-link"
    kad_ed_item_name_selector: str = ".b-case-chrono-ed-item-text"


class LoggingSettings(BaseSettings):
    """Настройки логирования."""

    model_config = ENV_CONFIG

    level: str = Field(default="INFO", alias="LOG_LEVEL")
    to_file: bool = Field(default=False, alias="LOG_TO_FILE")
    file_path: str = Field(default="parser.log", alias="LOG_FILE_PATH")

    @field_validator("level")
    @classmethod
    def normalize_level(cls, value: str) -> str:
        return (value or "INFO").strip().upper()

    @field_validator("file_path")
    @classmethod
    def normalize_file_path(cls, value: str) -> str:
        return value.strip() or "parser.log"


class AppSettings(BaseSettings):
    """Флаги режима запуска и пути к входным данным."""

    model_config = ENV_CONFIG

    data_fed_dir: str = Field(default="/app/data/fed", alias="DATA_FED_DIR")
    data_kad_dir: str = Field(default="/app/data/kad", alias="DATA_KAD_DIR")
    kad_only: bool = Field(default=False, alias="KAD_ONLY")
    fedresurs_only: bool = Field(default=False, alias="FEDRESURS_ONLY")

    @field_validator("data_fed_dir", "data_kad_dir")
    @classmethod
    def normalize_path(cls, value: str, info: ValidationInfo) -> str:
        """Нормализовать путь, если задан с пробелами."""
        normalized = value.strip()
        if normalized:
            return normalized
        if info.field_name == "data_kad_dir":
            return "/app/data/kad"
        return "/app/data/fed"


class Settings(BaseModel):

    database: DatabaseSettings = DatabaseSettings()
    parser: ParserSettings = ParserSettings()
    selectors: SelectorSettings = SelectorSettings()
    app: AppSettings = AppSettings()
    logging: LoggingSettings = LoggingSettings()


settings: Settings = Settings()
