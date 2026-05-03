import os
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    # MySQL master database (for multi-tenant management)
    MASTER_DB_HOST: str = "localhost"
    MASTER_DB_PORT: int = 3306
    MASTER_DB_SOCKET: str = "/var/lib/mysql/mysql.sock"
    MASTER_DB_USER: str = "xh_app"
    MASTER_DB_PASSWORD: str = ""
    MASTER_DB_NAME: str = "xh_master"

    # Init protection
    INIT_SECRET: str = ""

    # JWT
    SECRET_KEY: str = ""
    DEBUG: bool = False
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 120  # 2 hours

    # File upload
    UPLOAD_DIR: str = "/opt/xinghu/uploads"
    MAX_IMAGE_SIZE: int = 5 * 1024 * 1024  # 5MB

    # DeepSeek AI
    DEEPSEEK_API_KEY: str = ""
    DEEPSEEK_BASE_URL: str = "https://api.deepseek.com"
    DEEPSEEK_MODEL: str = "deepseek-chat"

    # Server
    SERVER_HOST: str = "0.0.0.0"
    SERVER_PORT: int = 8002
    BASE_URL: str = "https://starguard.upnow.ltd"

    class Config:
        env_file = ".env"

settings = Settings()
