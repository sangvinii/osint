#!/usr/bin/env python3
"""
OSINT Application - Точка входа.
Инструмент для анализа цифрового следа на основе публично доступных данных.

Использование:
    python main.py username <никнейм>     # Поиск никнейма на платформах
    python main.py telegram <username>    # Информация о пользователе Telegram
    python main.py history                # История запросов
    python main.py stats                  # Статистика

ЭТИЧЕСКИЕ НОРМЫ:
- Инструмент предназначен только для аудита собственной безопасности
- и журналистских расследований
- Соблюдайте законы вашей страны при использовании
"""

import sys
import asyncio
from pathlib import Path

import rich
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt

# Добавляем корневую директорию в путь импорта
sys.path.insert(0, str(Path(__file__).parent))

from config import config
from core.logger import setup_logger
from database import Database, QueryRecord
from utils.helpers import validate_username, sanitize_username

logger = setup_logger("main")
console = Console()


def print_banner():
    """Выводит приветственный баннер."""
    banner = """
[bold blue]╔═══════════════════════════════════════════════════╗[/bold blue]
[bold blue]║[/bold blue]         [bold white]OSINT Application v1.0[/bold white]                     [bold blue]║[/bold blue]
[bold blue]║[/bold blue]   [dim]Анализ цифрового следа (публичные данные)[/dim]    [bold blue]║[/bold blue]
[bold blue]╚═══════════════════════════════════════════════════╝[/bold blue]
    """
    console.print(banner)


def print_menu():
    """Выводит меню команд."""
    menu = """
[bold cyan]Доступные команды:[/bold cyan]
  [green]username[/green] <никнейм>     - Поиск никнейма на платформах (GitHub, Instagram, Twitter)
  [green]telegram[/green] <username>   - Информация о пользователе Telegram
  [green]history[/green]               - История запросов
  [green]stats[/green]                 - Статистика использования
  [green]exit[/green] / [green]quit[/green]          - Выход из приложения
  [green]help[/green]                  - Показать эту справку
    """
    console.print(menu)


async def cmd_username_search(username: str, db: Database):
    """
    Обрабатывает команду поиска никнейма.
    
    Args:
        username: Никнейм для поиска
        db: База данных
    """
    from modules.username_search import run_username_search
    
    # Очищаем и валидируем никнейм
    username = sanitize_username(username)
    
    if not validate_username(username):
        console.print("[red]Неверный формат никнейма.[/red]")
        console.print("[dim]Разрешены только буквы, цифры и подчеркивания (2-32 символа).[/dim]")
        return
    
    await run_username_search(username, db)


async def cmd_telegram_info(username: str, db: Database):
    """
    Обрабатывает команду получения информации о Telegram пользователе.
    
    Args:
        username: Username пользователя
        db: База данных
    """
    from modules.telegram_info import run_telegram_info
    
    # Очищаем username
    username = sanitize_username(username)
    
    if not username:
        console.print("[red]Укажите username пользователя.[/red]")
        return
    
    await run_telegram_info(username, db)


async def cmd_history(db: Database):
    """
    Отображает историю запросов.
    
    Args:
        db: База данных
    """
    from rich.table import Table
    
    records = await db.get_history(limit=20)
    
    if not records:
        console.print("[yellow]История пуста.[/yellow]")
        return
    
    table = Table(title="История запросов")
    table.add_column("ID", style="dim", justify="right")
    table.add_column("Тип", style="cyan")
    table.add_column("Запрос", style="white")
    table.add_column("Результат", style="green")
    table.add_column("Время", style="dim")
    table.add_column("Успех", justify="center")
    
    for record in records:
        success_icon = "[green]✓[/green]" if record.success else "[red]✗[/red]"
        table.add_row(
            str(record.id),
            record.query_type,
            record.query_value[:30],
            record.result_summary[:40],
            record.timestamp.strftime("%Y-%m-%d %H:%M"),
            success_icon
        )
    
    console.print(table)


async def cmd_stats(db: Database):
    """
    Отображает статистику использования.
    
    Args:
        db: База данных
    """
    from rich.panel import Panel
    
    db_stats = await db.get_stats()
    
    stats_text = f"""
[bold]Общее количество запросов:[/bold] {db_stats['total_queries']}
[bold]Успешных запросов:[/bold] {db_stats['successful_queries']}
[bold]Процент успеха:[/bold] {db_stats['success_rate']}

[bold cyan]По типам:[/bold cyan]
"""
    
    for query_type, count in db_stats.get('by_type', {}).items():
        stats_text += f"  • {query_type}: {count}\n"
    
    console.print(Panel(stats_text.strip(), title="📊 Статистика", border_style="blue"))


async def interactive_mode(db: Database):
    """
    Запускает интерактивный режим.
    
    Args:
        db: База данных
    """
    print_banner()
    print_menu()
    
    while True:
        try:
            command = Prompt.ask("\n[bold cyan]osint >[/bold cyan]").strip().lower()
            
            if not command:
                continue
            
            parts = command.split(maxsplit=1)
            cmd = parts[0]
            arg = parts[1] if len(parts) > 1 else None
            
            if cmd in ["exit", "quit", "q"]:
                console.print("[yellow]Выход из приложения...[/yellow]")
                break
            
            elif cmd == "help":
                print_menu()
            
            elif cmd == "username":
                if not arg:
                    arg = Prompt.ask("Введите никнейм для поиска")
                await cmd_username_search(arg, db)
            
            elif cmd == "telegram":
                if not arg:
                    arg = Prompt.ask("Введите username Telegram")
                await cmd_telegram_info(arg, db)
            
            elif cmd == "history":
                await cmd_history(db)
            
            elif cmd == "stats":
                await cmd_stats(db)
            
            else:
                console.print(f"[red]Неизвестная команда: {cmd}[/red]")
                console.print("[dim]Введите 'help' для списка команд.[/dim]")
                
        except KeyboardInterrupt:
            console.print("\n[yellow]Прервано пользователем.[/yellow]")
            break
        except Exception as e:
            logger.error(f"Ошибка при выполнении команды: {e}")
            console.print(f"[red]Ошибка: {e}[/red]")


async def main():
    """Основная функция приложения."""
    # Проверяем аргументы командной строки
    if len(sys.argv) > 1:
        # Режим командной строки
        command = sys.argv[1].lower()
        
        async with Database(config.database_path) as db:
            if command == "username" and len(sys.argv) >= 3:
                await cmd_username_search(sys.argv[2], db)
            elif command == "telegram" and len(sys.argv) >= 3:
                await cmd_telegram_info(sys.argv[2], db)
            elif command == "history":
                await cmd_history(db)
            elif command == "stats":
                await cmd_stats(db)
            else:
                console.print("[red]Неверные аргументы командной строки.[/red]")
                console.print("[dim]Используйте 'python main.py help' или запустите без аргументов для интерактивного режима.[/dim]")
                sys.exit(1)
    else:
        # Интерактивный режим
        async with Database(config.database_path) as db:
            await interactive_mode(db)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        console.print("\n[yellow]Работа приложения завершена.[/yellow]")
    except Exception as e:
        logger.exception(f"Критическая ошибка: {e}")
        console.print(f"[bold red]Критическая ошибка: {e}[/bold red]")
        sys.exit(1)
