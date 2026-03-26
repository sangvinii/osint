"""
Вспомогательные функции для OSINT приложения.
"""

import re
from typing import Optional


def validate_username(username: str) -> bool:
    """
    Проверяет валидность никнейма.
    
    Args:
        username: Никнейм для проверки
    
    Returns:
        True если никнейм валиден
    """
    if not username or len(username) < 2 or len(username) > 32:
        return False
    
    # Разрешаем только буквы, цифры и подчеркивания
    pattern = r'^[a-zA-Z0-9_]+$'
    return bool(re.match(pattern, username))


def sanitize_username(username: str) -> str:
    """
    Очищает никнейм от лишних символов.
    
    Args:
        username: Исходный никнейм
    
    Returns:
        Очищенный никнейм
    """
    # Убираем @ в начале
    username = username.lstrip('@')
    # Убираем пробелы
    username = username.strip()
    # Приводим к нижнему регистру
    username = username.lower()
    
    return username


def format_bytes(size: int) -> str:
    """
    Форматирует размер в байтах в человекочитаемый формат.
    
    Args:
        size: Размер в байтах
    
    Returns:
        Отформатированная строка
    """
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size < 1024.0:
            return f"{size:.2f} {unit}"
        size /= 1024.0
    return f"{size:.2f} PB"


def truncate_string(text: str, max_length: int = 50, suffix: str = "...") -> str:
    """
    Обрезает строку до максимальной длины.
    
    Args:
        text: Исходная строка
        max_length: Максимальная длина
        suffix: Суффикс для обрезанной строки
    
    Returns:
        Обрезанная строка
    """
    if len(text) <= max_length:
        return text
    
    return text[:max_length - len(suffix)] + suffix


def extract_usernames_from_text(text: str) -> list:
    """
    Извлекает упоминания пользователей из текста.
    
    Args:
        text: Исходный текст
    
    Returns:
        Список найденных никнеймов
    """
    # Паттерн для поиска @username
    pattern = r'@([a-zA-Z0-9_]{2,32})'
    return re.findall(pattern, text)


async def async_sleep(seconds: float):
    """
    Асинхронная задержка.
    
    Args:
        seconds: Количество секунд для задержки
    """
    import asyncio
    await asyncio.sleep(seconds)
