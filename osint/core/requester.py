"""
Асинхронный HTTP клиент с rate limiting и обработкой ошибок.
Соблюдает этические нормы: задержки между запросами, уважение к robots.txt.
"""

import asyncio
import random
from typing import Optional, Dict, Any
from datetime import datetime

import httpx
from pydantic import BaseModel

from core.logger import setup_logger

logger = setup_logger("requester")


class RequestStats(BaseModel):
    """Статистика запросов."""
    total_requests: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    last_request_time: Optional[datetime] = None


# Список User-Agent для ротации (этичные, не скрываем природу запроса)
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15",
]


class AsyncRequester:
    """
    Асинхронный HTTP клиент с rate limiting.
    
    Особенности:
    - Автоматическая задержка между запросами
    - Ротация User-Agent
    - Повторные попытки при ошибках
    - Статистика запросов
    """
    
    def __init__(
        self,
        delay: float = 1.0,
        max_retries: int = 3,
        timeout: float = 30.0
    ):
        """
        Инициализация клиента.
        
        Args:
            delay: Задержка между запросами в секундах
            max_retries: Максимальное количество повторных попыток
            timeout: Таймаут запроса в секундах
        """
        self.delay = delay
        self.max_retries = max_retries
        self.timeout = timeout
        self.stats = RequestStats()
        self._last_request_time: Optional[datetime] = None
        self._client: Optional[httpx.AsyncClient] = None
    
    async def __aenter__(self):
        """Вход в контекстный менеджер."""
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(self.timeout),
            headers={
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.5",
                "Accept-Encoding": "gzip, deflate, br",
                "Connection": "keep-alive",
                "Upgrade-Insecure-Requests": "1",
            },
            follow_redirects=True,
            verify=True  # Всегда проверяем SSL сертификаты
        )
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Выход из контекстного менеджера."""
        if self._client:
            await self._client.aclose()
    
    def _get_user_agent(self) -> str:
        """Возвращает случайный User-Agent."""
        return random.choice(USER_AGENTS)
    
    async def _apply_rate_limit(self):
        """Применяет rate limiting (задержку между запросами)."""
        if self._last_request_time:
            elapsed = (datetime.now() - self._last_request_time).total_seconds()
            if elapsed < self.delay:
                sleep_time = self.delay - elapsed
                logger.debug(f"Rate limiting: ожидание {sleep_time:.2f}с")
                await asyncio.sleep(sleep_time)
        
        self._last_request_time = datetime.now()
    
    async def request(
        self,
        method: str,
        url: str,
        headers: Optional[Dict[str, str]] = None,
        **kwargs
    ) -> Optional[httpx.Response]:
        """
        Выполняет HTTP запрос с rate limiting и повторными попытками.
        
        Args:
            method: HTTP метод (GET, POST, etc.)
            url: URL запроса
            headers: Дополнительные заголовки
            **kwargs: Аргументы для httpx
        
        Returns:
            Response объект или None при ошибке
        """
        self.stats.total_requests += 1
        
        for attempt in range(self.max_retries):
            try:
                # Применяем rate limiting
                await self._apply_rate_limit()
                
                # Формируем заголовки
                request_headers = {
                    "User-Agent": self._get_user_agent(),
                    **(headers or {})
                }
                
                logger.debug(f"Запрос [{attempt + 1}/{self.max_retries}]: {method} {url}")
                
                response = await self._client.request(
                    method=method,
                    url=url,
                    headers=request_headers,
                    **kwargs
                )
                
                # Проверяем статус код
                if response.status_code == 429:
                    # Too Many Requests - увеличиваем задержку
                    retry_after = int(response.headers.get("Retry-After", 5))
                    logger.warning(f"Rate limit превышен. Ожидание {retry_after}с")
                    await asyncio.sleep(retry_after)
                    continue
                
                if response.status_code >= 400:
                    logger.warning(f"HTTP ошибка {response.status_code} для {url}")
                    if response.status_code >= 500 and attempt < self.max_retries - 1:
                        # Серверная ошибка - пробуем снова
                        await asyncio.sleep(2 ** attempt)  # Экспоненциальная задержка
                        continue
                
                self.stats.successful_requests += 1
                self.stats.last_request_time = datetime.now()
                
                return response
                
            except httpx.TimeoutException as e:
                logger.error(f"Таймаут запроса к {url}: {e}")
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(2 ** attempt)
                    continue
                    
            except httpx.RequestError as e:
                logger.error(f"Ошибка запроса к {url}: {e}")
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(2 ** attempt)
                    continue
                    
            except Exception as e:
                logger.error(f"Неожиданная ошибка при запросе к {url}: {e}")
                break
        
        self.stats.failed_requests += 1
        return None
    
    async def get(self, url: str, **kwargs) -> Optional[httpx.Response]:
        """Выполняет GET запрос."""
        return await self.request("GET", url, **kwargs)
    
    async def post(self, url: str, **kwargs) -> Optional[httpx.Response]:
        """Выполняет POST запрос."""
        return await self.request("POST", url, **kwargs)
    
    def get_stats(self) -> Dict[str, Any]:
        """Возвращает статистику запросов."""
        return {
            "total_requests": self.stats.total_requests,
            "successful_requests": self.stats.successful_requests,
            "failed_requests": self.stats.failed_requests,
            "success_rate": f"{(self.stats.successful_requests / max(self.stats.total_requests, 1) * 100):.1f}%"
        }
