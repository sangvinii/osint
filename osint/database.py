"""
База данных для хранения истории запросов.
Использует SQLite и aiosqlite для асинхронной работы.
"""

import asyncio
from datetime import datetime
from typing import Optional, List, Dict, Any
from pathlib import Path

import aiosqlite
from pydantic import BaseModel

from core.logger import setup_logger

logger = setup_logger("database")


class QueryRecord(BaseModel):
    """Запись о запросе в истории."""
    id: Optional[int] = None
    query_type: str  # тип запроса (username_search, telegram_info, etc.)
    query_value: str  # значение запроса (никнейм, username, etc.)
    result_summary: str  # краткое описание результата
    timestamp: datetime = None
    success: bool = True
    
    def __init__(self, **data):
        if "timestamp" not in data or data["timestamp"] is None:
            data["timestamp"] = datetime.now()
        super().__init__(**data)


class Database:
    """Асинхронная работа с SQLite базой данных."""
    
    def __init__(self, db_path: str = "osint_history.db"):
        """
        Инициализация базы данных.
        
        Args:
            db_path: Путь к файлу базы данных
        """
        self.db_path = Path(db_path)
        self._connection: Optional[aiosqlite.Connection] = None
    
    async def connect(self):
        """Подключается к базе данных и создает таблицы."""
        self._connection = await aiosqlite.connect(self.db_path)
        await self._init_db()
        logger.info(f"База данных подключена: {self.db_path}")
    
    async def close(self):
        """Закрывает соединение с базой данных."""
        if self._connection:
            await self._connection.close()
            logger.debug("Соединение с базой данных закрыто")
    
    async def _init_db(self):
        """Создает необходимые таблицы."""
        await self._connection.execute("""
            CREATE TABLE IF NOT EXISTS query_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                query_type TEXT NOT NULL,
                query_value TEXT NOT NULL,
                result_summary TEXT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                success INTEGER DEFAULT 1
            )
        """)
        
        # Создаем индекс для быстрого поиска по времени
        await self._connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_timestamp 
            ON query_history(timestamp DESC)
        """)
        
        await self._connection.commit()
        logger.debug("Таблицы базы данных инициализированы")
    
    async def add_record(self, record: QueryRecord) -> int:
        """
        Добавляет запись в историю запросов.
        
        Args:
            record: Объект записи
        
        Returns:
            ID добавленной записи
        """
        cursor = await self._connection.execute(
            """
            INSERT INTO query_history (query_type, query_value, result_summary, timestamp, success)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                record.query_type,
                record.query_value,
                record.result_summary,
                record.timestamp.isoformat(),
                1 if record.success else 0
            )
        )
        await self._connection.commit()
        
        record.id = cursor.lastrowid
        logger.debug(f"Добавлена запись в историю: ID={record.id}, type={record.query_type}")
        
        return record.id
    
    async def get_history(
        self,
        limit: int = 50,
        query_type: Optional[str] = None
    ) -> List[QueryRecord]:
        """
        Получает историю запросов.
        
        Args:
            limit: Максимальное количество записей
            query_type: Фильтр по типу запроса
        
        Returns:
            Список записей истории
        """
        if query_type:
            cursor = await self._connection.execute(
                """
                SELECT id, query_type, query_value, result_summary, timestamp, success
                FROM query_history
                WHERE query_type = ?
                ORDER BY timestamp DESC
                LIMIT ?
                """,
                (query_type, limit)
            )
        else:
            cursor = await self._connection.execute(
                """
                SELECT id, query_type, query_value, result_summary, timestamp, success
                FROM query_history
                ORDER BY timestamp DESC
                LIMIT ?
                """,
                (limit,)
            )
        
        rows = await cursor.fetchall()
        
        records = []
        for row in rows:
            records.append(QueryRecord(
                id=row[0],
                query_type=row[1],
                query_value=row[2],
                result_summary=row[3],
                timestamp=datetime.fromisoformat(row[4]),
                success=bool(row[5])
            ))
        
        return records
    
    async def search_by_value(self, value: str) -> List[QueryRecord]:
        """
        Ищет записи по значению запроса.
        
        Args:
            value: Значение для поиска (частичное совпадение)
        
        Returns:
            Список найденных записей
        """
        cursor = await self._connection.execute(
            """
            SELECT id, query_type, query_value, result_summary, timestamp, success
            FROM query_history
            WHERE query_value LIKE ?
            ORDER BY timestamp DESC
            """,
            (f"%{value}%",)
        )
        
        rows = await cursor.fetchall()
        
        records = []
        for row in rows:
            records.append(QueryRecord(
                id=row[0],
                query_type=row[1],
                query_value=row[2],
                result_summary=row[3],
                timestamp=datetime.fromisoformat(row[4]),
                success=bool(row[5])
            ))
        
        return records
    
    async def get_stats(self) -> Dict[str, Any]:
        """
        Получает статистику по запросам.
        
        Returns:
            Словарь со статистикой
        """
        # Общее количество запросов
        cursor = await self._connection.execute(
            "SELECT COUNT(*) FROM query_history"
        )
        total = (await cursor.fetchone())[0]
        
        # Количество успешных запросов
        cursor = await self._connection.execute(
            "SELECT COUNT(*) FROM query_history WHERE success = 1"
        )
        successful = (await cursor.fetchone())[0]
        
        # Запросов по типам
        cursor = await self._connection.execute(
            """
            SELECT query_type, COUNT(*) as count
            FROM query_history
            GROUP BY query_type
            ORDER BY count DESC
            """
        )
        by_type = {row[0]: row[1] for row in await cursor.fetchall()}
        
        return {
            "total_queries": total,
            "successful_queries": successful,
            "success_rate": f"{(successful / max(total, 1) * 100):.1f}%",
            "by_type": by_type
        }
    
    async def __aenter__(self):
        """Вход в контекстный менеджер."""
        await self.connect()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Выход из контекстного менеджера."""
        await self.close()
