from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Database
    DATABASE_URL: str = "sqlite:///./threads_farmer.db"

    # Connection pool
    DB_POOL_SIZE: int = 10        # số connection thường trực trong pool
    DB_MAX_OVERFLOW: int = 20     # số connection tạm thêm khi pool đầy
    DB_POOL_TIMEOUT: int = 30     # giây chờ lấy connection trước khi raise
    DB_POOL_RECYCLE: int = 1800   # giây trước khi recycle connection (tránh stale)
    DB_POOL_PRE_PING: bool = True  # kiểm tra connection còn sống trước khi dùng

    # LLM provider default: "openai" | "gemini"
    LLM_PROVIDER: str = "openai"

    # OpenAI
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    OPENAI_TEMPERATURE: float = 0.0
    OPENAI_BASE_URL: str = ""

    # Gemini
    GOOGLE_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.0-flash"
    GEMINI_TEMPERATURE: float = 0.0
    GEMINI_BASE_URL: str = ""

    # Threads API (chính thức)
    THREADS_APP_ID: str = ""
    THREADS_APP_SECRET: str = ""
    THREADS_REDIRECT_URI: str = ""
    THREADS_API_VERSION: str = "v1.0"

    # Telegram (duyệt bản nháp + cảnh báo). Không bao giờ log token.
    TELEGRAM_BOT_TOKEN: SecretStr | None = None
    TELEGRAM_ADMIN_CHAT_IDS: list[int] = []

    # Persona agent
    PERSONA_LLM_PROVIDER: str = "openai"
    PERSONA_LLM_MODEL: str = "gemini-advanced"
    PERSONA_LLM_TEMPERATURE: float = 0.8  # chỉ cho persona; planning agent vẫn dùng OPENAI_TEMPERATURE

    # App
    APP_ENV: str = "development"
    DEBUG: bool = False


settings = Settings()
