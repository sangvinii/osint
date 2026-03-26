"""
Модуль логирования для OSINT приложения.
Настраивает структурированное логирование с выводом в консоль и файл.
"""

import logging
from pathlib import Path
from rich.logging import RichHandler
from rich.console import Console

console = Console()


def setup_logger(name: str, log_file: str = "osint.log", level: str = "INFO") -> logging.Logger:
    """
    Настраивает логгер с выводом в консоль (Rich) и файл.
    
    Args:
        name: Имя логгера
        log_file: Путь к файлу логов
        level: Уровень логирования
    
    Returns:
        Настроенный логгер
    """
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    
    # Очищаем существующие хендлеры
    logger.handlers.clear()
    
    # Формат для файла
    file_formatter = logging.Formatter(
        "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    
    # Файловый хендлер
    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setFormatter(file_formatter)
        file_handler.setLevel(logging.DEBUG)
        logger.addHandler(file_handler)
    
    # Консольный хендлер с Rich
    rich_handler = RichHandler(
        console=console,
        rich_tracebacks=True,
        tracebacks_show_locals=False,
        markup=True
    )
    rich_handler.setLevel(logging.INFO)
    logger.addHandler(rich_handler)
    
    return logger
