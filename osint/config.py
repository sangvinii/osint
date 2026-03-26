"""
Конфигурация приложения.
Загружает настройки из .env файла и валидирует через Pydantic.
"""

import os
from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, field_validator


class Config(BaseSettings):
    """Конфигурация приложения."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )
    
    # Telegram API (обязательно для модуля telegram_info)
    telegram_api_id: Optional[int] = Field(default=None, description="Telegram API ID")
    telegram_api_hash: Optional[str] = Field(default=None, description="Telegram API Hash")
    
    # Rate Limiting
    request_delay: float = Field(default=1.0, ge=0, description="Задержка между запросами в секундах")
    max_retries: int = Field(default=3, ge=1, description="Максимальное количество повторных попыток")
    
    # Database
    database_path: str = Field(default="osint_history.db", description="Путь к базе данных SQLite")
    
    # Logging
    log_level: str = Field(default="INFO", description="Уровень логирования")
    log_file: str = Field(default="osint.log", description="Путь к файлу логов")
    
    @field_validator("telegram_api_id")
    @classmethod
    def validate_telegram_api_id(cls, v: Optional[int]) -> Optional[int]:
        """Валидация Telegram API ID."""
        if v is not None and v <= 0:
            raise ValueError("Telegram API ID должен быть положительным числом")
        return v
    
    @field_validator("telegram_api_hash")
    @classmethod
    def validate_telegram_api_hash(cls, v: Optional[str]) -> Optional[str]:
        """Валидация Telegram API Hash."""
        if v is not None and len(v) < 10:
            raise ValueError("Telegram API Hash слишком короткий")
        return v
    
    @property
    def telegram_configured(self) -> bool:
        """Проверяет, настроен ли Telegram."""
        return self.telegram_api_id is not None and self.telegram_api_hash is not None
    
    @property
    def database_full_path(self) -> Path:
        """Возвращает полный путь к базе данных."""
        return Path(self.database_path)


def load_config() -> Config:
    """
    Загружает конфигурацию из .env файла.
    
    Returns:
        Объект конфигурации
    """
    # Проверяем наличие .env файла в текущей директории и в родительской
    env_paths = [Path(".env"), Path(__file__).parent / ".env"]
    
    for env_path in env_paths:
        if env_path.exists():
            os.environ["ENV_FILE"] = str(env_path)
            break
    
    config = Config()
    
    # Выводим предупреждение если Telegram не настроен
    if not config.telegram_configured:
        print("[yellow]⚠ Предупреждение: Telegram API не настроен.[/yellow]")
        print("[yellow]  Модуль telegram_info будет недоступен.[/yellow]")
        print("[yellow]  Скопируйте .env.example в .env и заполните credentials.[/yellow]")
    
    return config


# Глобальный экземпляр конфигурации
config = load_config()
