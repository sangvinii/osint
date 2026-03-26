"""
Модуль поиска никнейма на различных платформах.
Проверяет наличие пользователя на GitHub, Instagram, Twitter (X).

ЭТИЧЕСКИЕ НОРМЫ:
- Соблюдение rate limiting между запросами
- Проверка только публично доступных данных
- Уважение к Terms of Service платформ
"""

from typing import Dict, List, Optional
from dataclasses import dataclass

import httpx
from rich.console import Console
from rich.table import Table

from core.requester import AsyncRequester
from core.logger import setup_logger
from database import Database, QueryRecord

logger = setup_logger("username_search")
console = Console()


@dataclass
class PlatformResult:
    """Результат проверки на платформе."""
    platform: str
    url: str
    exists: bool
    status_code: Optional[int] = None
    error: Optional[str] = None


class UsernameSearchModule:
    """
    Модуль поиска никнейма на популярных платформах.
    
    Поддерживаемые платформы:
    - GitHub
    - Instagram
    - Twitter (X)
    """
    
    # Конфигурация платформ
    # Используем только публичные API и страницы
    PLATFORMS = {
        "github": {
            "url_template": "https://github.com/{username}",
            "check_method": "status_code",
            "exists_codes": [200],
            "not_exists_codes": [404],
        },
        "instagram": {
            "url_template": "https://www.instagram.com/{username}/",
            "check_method": "status_code",
            "exists_codes": [200],
            "not_exists_codes": [404],
        },
        "twitter": {
            "url_template": "https://twitter.com/{username}",
            "check_method": "status_code",
            "exists_codes": [200],
            "not_exists_codes": [404],
        },
    }
    
    def __init__(self, requester: AsyncRequester, database: Optional[Database] = None):
        """
        Инициализация модуля.
        
        Args:
            requester: HTTP клиент для запросов
            database: База данных для сохранения истории (опционально)
        """
        self.requester = requester
        self.database = database
    
    async def check_platform(
        self,
        username: str,
        platform: str
    ) -> PlatformResult:
        """
        Проверяет наличие никнейма на конкретной платформе.
        
        Args:
            username: Никнейм для проверки
            platform: Название платформы
        
        Returns:
            Результат проверки
        """
        if platform not in self.PLATFORMS:
            return PlatformResult(
                platform=platform,
                url="",
                exists=False,
                error=f"Неизвестная платформа: {platform}"
            )
        
        config = self.PLATFORMS[platform]
        url = config["url_template"].format(username=username)
        
        logger.info(f"Проверка {platform} для @{username}")
        
        try:
            response = await self.requester.get(url)
            
            if response is None:
                return PlatformResult(
                    platform=platform,
                    url=url,
                    exists=False,
                    error="Не удалось выполнить запрос"
                )
            
            status_code = response.status_code
            exists = status_code in config["exists_codes"]
            
            # Дополнительные проверки для некоторых платформ
            if platform == "github" and exists:
                # Проверяем, что это действительно профиль пользователя, а не организация
                try:
                    data = response.json()
                    # Если это API ответ, проверяем наличие поля login
                    if isinstance(data, dict) and "login" not in data:
                        exists = False
                except:
                    # Не JSON, оставляем как есть
                    pass
            
            return PlatformResult(
                platform=platform,
                url=url,
                exists=exists,
                status_code=status_code
            )
            
        except Exception as e:
            logger.error(f"Ошибка при проверке {platform}: {e}")
            return PlatformResult(
                platform=platform,
                url=url,
                exists=False,
                error=str(e)
            )
    
    async def search(
        self,
        username: str,
        platforms: Optional[List[str]] = None
    ) -> Dict[str, PlatformResult]:
        """
        Выполняет поиск никнейма на всех или указанных платформах.
        
        Args:
            username: Никнейм для поиска
            platforms: Список платформ для проверки (None = все)
        
        Returns:
            Словарь с результатами по платформам
        """
        if platforms is None:
            platforms = list(self.PLATFORMS.keys())
        
        console.print(f"\n[bold blue]🔍 Поиск никнейма:[/bold blue] [cyan]@{username}[/cyan]")
        console.print(f"[dim]Платформы: {', '.join(platforms)}[/dim]\n")
        
        results = {}
        
        for platform in platforms:
            result = await self.check_platform(username, platform)
            results[platform] = result
            
            # Визуальный вывод результата
            if result.exists:
                console.print(f"  [green]✓[/green] {platform}: [bold green]НАЙДЕН[/bold green]")
                console.print(f"    [dim]{result.url}[/dim]")
            elif result.error:
                console.print(f"  [red]✗[/red] {platform}: [red]ОШИБКА[/red] - {result.error}")
            else:
                console.print(f"  [yellow]○[/yellow] {platform}: не найден")
        
        # Сохраняем в базу данных
        if self.database:
            found_platforms = [p for p, r in results.items() if r.exists]
            summary = f"Найден на: {', '.join(found_platforms)}" if found_platforms else "Не найден"
            
            record = QueryRecord(
                query_type="username_search",
                query_value=username,
                result_summary=summary,
                success=True
            )
            await self.database.add_record(record)
        
        return results
    
    def display_results_table(self, results: Dict[str, PlatformResult]):
        """
        Отображает результаты в виде таблицы.
        
        Args:
            results: Словарь с результатами
        """
        table = Table(title="Результаты поиска никнейма")
        table.add_column("Платформа", style="cyan")
        table.add_column("Статус", justify="center")
        table.add_column("URL", style="dim")
        table.add_column("Код ответа", justify="center")
        
        for platform, result in sorted(results.items()):
            if result.exists:
                status = "[green]✓ Найден[/green]"
            elif result.error:
                status = f"[red]✗ Ошибка[/red]"
            else:
                status = "[yellow]○ Не найден[/yellow]"
            
            table.add_row(
                platform.capitalize(),
                status,
                result.url if result.url else "-",
                str(result.status_code) if result.status_code else "-"
            )
        
        console.print(table)


async def run_username_search(username: str, db: Optional[Database] = None):
    """
    Запускает модуль поиска никнейма.
    
    Args:
        username: Никнейм для поиска
        db: База данных (опционально)
    
    Returns:
        Словарь с результатами
    """
    from config import config
    
    async with AsyncRequester(
        delay=config.request_delay,
        max_retries=config.max_retries
    ) as requester:
        module = UsernameSearchModule(requester, db)
        results = await module.search(username)
        module.display_results_table(results)
        
        stats = requester.get_stats()
        console.print(f"\n[dim]Статистика запросов: {stats}[/dim]")
        
        return results
