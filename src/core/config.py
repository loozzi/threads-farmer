from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Database
    DATABASE_URL: str = "sqlite:///./threads_farmer.db"

    # Connection pool
    DB_POOL_SIZE: int = 10        # số connection thường trực trong pool
    DB_MAX_OVERFLOW: int = 20     # số connection tạm thêm khi pool đầy
    DB_POOL_TIMEOUT: int = 30     # giây chờ lấy connection trước khi raise
    DB_POOL_RECYCLE: int = 1800   # giây trước khi recycle connection (tránh stale)
    DB_POOL_PRE_PING: bool = True # kiểm tra connection còn sống trước khi dùng

    # App
    APP_ENV: str = "development"
    DEBUG: bool = False


settings = Settings()
