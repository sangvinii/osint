"""
Модуль получения информации о пользователе Telegram.
Использует Telethon для работы с Telegram API.

ЭТИЧЕСКИЕ НОРМЫ:
- Получение только публично доступной информации
- Соблюдение rate limiting Telegram API
- Не используется для спама или harassment

ВАЖНО: Для работы модуля необходимо настроить TELEGRAM_API_ID и TELEGRAM_API_HASH
Получить их можно на https://my.telegram.org/apps
"""

from typing import Optional, Dict, Any
from datetime import datetime

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from core.logger import setup_logger
from database import Database, QueryRecord

logger = setup_logger("telegram_info")
console = Console()


class TelegramInfoModule:
    """
    Модуль получения информации о пользователе Telegram.
    
    Получает публичную информацию:
    - ID пользователя
    - Имя и фамилия
    - Username (@username)
    - Биография (если публичная)
    - Статус (онлайн/офлайн)
    - Количество общих чатов (если доступно)
    """
    
    def __init__(
        self,
        api_id: int,
        api_hash: str,
        database: Optional[Database] = None
    ):
        """
        Инициализация модуля.
        
        Args:
            api_id: Telegram API ID
            api_hash: Telegram API Hash
            database: База данных для сохранения истории (опционально)
        """
        self.api_id = api_id
        self.api_hash = api_hash
        self.database = database
        self._client = None
    
    async def connect(self):
        """Подключается к Telegram."""
        from telethon import TelegramClient
        
        # Создаем клиент с сессионным файлом в памяти
        self._client = TelegramClient(
            "osint_session",
            self.api_id,
            self.api_hash
        )
        
        await self._client.start()
        logger.info("Подключено к Telegram API")
    
    async def disconnect(self):
        """Отключается от Telegram."""
        if self._client:
            await self._client.disconnect()
            logger.debug("Отключено от Telegram API")
    
    async def get_user_info(self, username: str) -> Optional[Dict[str, Any]]:
        """
        Получает информацию о пользователе Telegram.
        
        Args:
            username: Username пользователя (с @ или без)
        
        Returns:
            Словарь с информацией о пользователе или None
        """
        if not self._client:
            await self.connect()
        
        # Убираем @ если есть
        username = username.lstrip("@")
        
        logger.info(f"Поиск информации о пользовате Telegram: @{username}")
        console.print(f"\n[bold blue]📱 Telegram:[/bold blue] [cyan]@{username}[/cyan]\n")
        
        try:
            # Получаем информацию о пользователе
            entity = await self._client.get_entity(username)
            
            if entity is None:
                console.print("[red]Пользователь не найден[/red]")
                return None
            
            # Извлекаем публичную информацию
            user_info = {
                "id": entity.id,
                "first_name": getattr(entity, "first_name", None),
                "last_name": getattr(entity, "last_name", None),
                "username": getattr(entity, "username", None),
                "phone": getattr(entity, "phone", None),  # Только если это ваш контакт
                "bio": getattr(entity, "about", None),
                "is_bot": getattr(entity, "bot", False),
                "is_verified": getattr(entity, "verified", False),
                "is_premium": getattr(entity, "premium", False),
                "photo_exists": getattr(entity, "photo", None) is not None,
                "restriction_reason": getattr(entity, "restriction_reason", None),
            }
            
            # Форматируем полное имя
            full_name = " ".join(filter(None, [user_info["first_name"], user_info["last_name"]]))
            user_info["full_name"] = full_name if full_name else "Не указано"
            
            # Определяем статус
            if hasattr(entity, "status"):
                from telethon.tl.types import UserStatusOnline, UserStatusOffline, UserStatusRecently, UserStatusLastMonth, UserStatusLastWeek
                status = entity.status
                
                if isinstance(status, UserStatusOnline):
                    user_info["status"] = "Онлайн"
                elif isinstance(status, UserStatusOffline):
                    was_online = status.was_online
                    if was_online:
                        user_info["status"] = f"Был(а) онлайн: {was_online.strftime('%Y-%m-%d %H:%M')}"
                    else:
                        user_info["status"] = "Офлайн"
                elif isinstance(status, UserStatusRecently):
                    user_info["status"] = "Был(а) недавно"
                elif isinstance(status, UserStatusLastMonth):
                    user_info["status"] = "Был(а) в течение месяца"
                elif isinstance(status, UserStatusLastWeek):
                    user_info["status"] = "Был(а) в течение недели"
                else:
                    user_info["status"] = "Неизвестно"
            else:
                user_info["status"] = "Скрыт"
            
            # Выводим информацию
            self._display_user_info(user_info)
            
            # Сохраняем в базу данных
            if self.database:
                summary = f"Telegram: {user_info['full_name']} (@{user_info['username'] or 'no_username'})"
                record = QueryRecord(
                    query_type="telegram_info",
                    query_value=username,
                    result_summary=summary,
                    success=True
                )
                await self.database.add_record(record)
            
            return user_info
            
        except Exception as e:
            error_msg = str(e)
            logger.error(f"Ошибка при получении информации о пользователе: {error_msg}")
            
            # Обрабатываем частые ошибки
            if "Could not find the input entity" in error_msg:
                console.print("[red]Пользователь не найден. Возможно, он скрыл свой профиль.[/red]")
            elif "PEER_ID_INVALID" in error_msg:
                console.print("[red]Ошибка: PEER_ID_INVALID. Пользователь может быть скрыт.[/red]")
            else:
                console.print(f"[red]Ошибка: {error_msg}[/red]")
            
            # Сохраняем ошибку в базу данных
            if self.database:
                record = QueryRecord(
                    query_type="telegram_info",
                    query_value=username,
                    result_summary=f"Ошибка: {error_msg}",
                    success=False
                )
                await self.database.add_record(record)
            
            return None
    
    def _display_user_info(self, info: Dict[str, Any]):
        """
        Отображает информацию о пользователе в красивом формате.
        
        Args:
            info: Словарь с информацией о пользователе
        """
        table = Table(title="Информация о пользователе Telegram", box=None)
        table.add_column("Параметр", style="cyan", no_wrap=True)
        table.add_column("Значение", style="white")
        
        # Добавляем строки с информацией
        table.add_row("ID", str(info["id"]))
        table.add_row("Полное имя", info["full_name"])
        
        if info["username"]:
            table.add_row("Username", f"@{info['username']}")
        else:
            table.add_row("Username", "[dim]Не указан[/dim]")
        
        if info["bio"]:
            # Обрезаем длинную биографию
            bio = info["bio"][:100] + "..." if len(info["bio"]) > 100 else info["bio"]
            table.add_row("Биография", bio)
        else:
            table.add_row("Биография", "[dim]Не указана[/dim]")
        
        table.add_row("Статус", info["status"])
        
        # Дополнительные флаги
        flags = []
        if info["is_bot"]:
            flags.append("🤖 Бот")
        if info["is_verified"]:
            flags.append("✓ Верифицирован")
        if info["is_premium"]:
            flags.append("⭐ Premium")
        if info["photo_exists"]:
            flags.append("📷 Есть фото")
        
        if flags:
            table.add_row("Флаги", " ".join(flags))
        
        if info["restriction_reason"]:
            table.add_row("Ограничения", f"[yellow]{info['restriction_reason']}[/yellow]")
        
        console.print(table)
    
    async def __aenter__(self):
        """Вход в контекстный менеджер."""
        await self.connect()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Выход из контекстного менеджера."""
        await self.disconnect()


async def run_telegram_info(username: str, db: Optional[Database] = None):
    """
    Запускает модуль получения информации о Telegram пользователе.
    
    Args:
        username: Username пользователя
        db: База данных (опционально)
    
    Returns:
        Словарь с информацией о пользователе или None
    """
    from config import config
    
    if not config.telegram_configured:
        console.print("\n[bold red]⚠ Ошибка: Telegram API не настроен![/bold red]")
        console.print("[yellow]Для использования этого модуля необходимо:[/yellow]")
        console.print("1. Получить API ключи на https://my.telegram.org/apps")
        console.print("2. Скопировать .env.example в .env")
        console.print("3. Заполнить TELEGRAM_API_ID и TELEGRAM_API_HASH")
        return None
    
    async with TelegramInfoModule(
        api_id=config.telegram_api_id,
        api_hash=config.telegram_api_hash,
        database=db
    ) as module:
        return await module.get_user_info(username)
