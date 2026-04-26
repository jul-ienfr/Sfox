"""
Async Executor - Helper pour migration complète vers async/await.

Fournit des utilitaires pour exécuter du code async et sync ensemble,
et migrer progressivement vers une architecture 100% async.

Amélioration #5
"""

import logging
import asyncio
import functools
from typing import Callable, Any, Coroutine, Optional, List, TypeVar
from concurrent.futures import ThreadPoolExecutor
import time

logger = logging.getLogger("addon-card-checker.async_executor")

T = TypeVar('T')


class AsyncExecutor:
    """
    Helper pour exécution async/await avec support legacy sync.

    Features:
    - Exécution de fonctions async depuis code sync
    - Exécution de fonctions sync depuis code async
    - Pool de threads pour operations I/O bloquantes
    - Batch execution avec concurrence contrôlée
    - Timeout et gestion d'erreurs
    """

    def __init__(
        self,
        max_workers: Optional[int] = None,
        max_concurrent_tasks: int = 50
    ):
        """
        Initialize async executor.

        Args:
            max_workers: Nombre de workers pour ThreadPoolExecutor (None = auto)
            max_concurrent_tasks: Maximum de tâches async concurrentes
        """
        self.max_workers = max_workers
        self.max_concurrent_tasks = max_concurrent_tasks

        # Thread pool pour code sync
        self.thread_pool = ThreadPoolExecutor(max_workers=max_workers)

        # Semaphore pour limiter concurrence
        self._semaphore: Optional[asyncio.Semaphore] = None

        # Event loop
        self._loop: Optional[asyncio.AbstractEventLoop] = None

        logger.info(f"Async Executor initialized (max_workers={max_workers}, max_concurrent={max_concurrent_tasks})")

    def _get_or_create_loop(self) -> asyncio.AbstractEventLoop:
        """Récupère ou crée un event loop."""
        try:
            return asyncio.get_running_loop()
        except RuntimeError:
            if self._loop is None or self._loop.is_closed():
                self._loop = asyncio.new_event_loop()
                asyncio.set_event_loop(self._loop)
            return self._loop

    def _get_semaphore(self) -> asyncio.Semaphore:
        """Récupère ou crée le semaphore."""
        if self._semaphore is None:
            self._semaphore = asyncio.Semaphore(self.max_concurrent_tasks)
        return self._semaphore

    async def run_sync_in_executor(
        self,
        func: Callable[..., T],
        *args,
        **kwargs
    ) -> T:
        """
        Exécute une fonction synchrone dans un thread pool.

        Args:
            func: Fonction synchrone à exécuter
            *args, **kwargs: Arguments pour la fonction

        Returns:
            Résultat de la fonction
        """
        loop = asyncio.get_running_loop()
        partial_func = functools.partial(func, *args, **kwargs)
        result = await loop.run_in_executor(self.thread_pool, partial_func)
        return result

    def run_async_from_sync(
        self,
        coro: Coroutine[Any, Any, T],
        timeout: Optional[float] = None
    ) -> T:
        """
        Exécute une coroutine depuis du code synchrone.

        Args:
            coro: Coroutine à exécuter
            timeout: Timeout en secondes (None = pas de timeout)

        Returns:
            Résultat de la coroutine
        """
        loop = self._get_or_create_loop()

        # Si on est déjà dans un event loop, utiliser create_task
        try:
            asyncio.get_running_loop()
            # On est dans un loop, utiliser asyncio.create_task
            task = asyncio.create_task(coro)
            if timeout:
                return asyncio.wait_for(task, timeout=timeout)
            return task
        except RuntimeError:
            # Pas de loop running, utiliser run_until_complete
            if timeout:
                coro_with_timeout = asyncio.wait_for(coro, timeout=timeout)
                return loop.run_until_complete(coro_with_timeout)
            return loop.run_until_complete(coro)

    async def execute_with_timeout(
        self,
        coro: Coroutine[Any, Any, T],
        timeout: float,
        default: Optional[T] = None
    ) -> T:
        """
        Exécute une coroutine avec timeout.

        Args:
            coro: Coroutine à exécuter
            timeout: Timeout en secondes
            default: Valeur par défaut si timeout

        Returns:
            Résultat ou valeur par défaut
        """
        try:
            return await asyncio.wait_for(coro, timeout=timeout)
        except asyncio.TimeoutError:
            logger.warning(f"Task timed out after {timeout}s")
            return default

    async def execute_batch(
        self,
        coros: List[Coroutine[Any, Any, T]],
        return_exceptions: bool = True
    ) -> List[T]:
        """
        Exécute un batch de coroutines avec concurrence limitée.

        Args:
            coros: Liste de coroutines
            return_exceptions: Si True, retourne exceptions au lieu de raise

        Returns:
            Liste de résultats
        """
        semaphore = self._get_semaphore()

        async def _bounded_coro(coro):
            async with semaphore:
                return await coro

        bounded_coros = [_bounded_coro(coro) for coro in coros]
        return await asyncio.gather(*bounded_coros, return_exceptions=return_exceptions)

    async def execute_batch_with_progress(
        self,
        coros: List[Coroutine[Any, Any, T]],
        progress_callback: Optional[Callable[[int, int], None]] = None,
        return_exceptions: bool = True
    ) -> List[T]:
        """
        Exécute un batch avec callback de progression.

        Args:
            coros: Liste de coroutines
            progress_callback: Callback(completed, total)
            return_exceptions: Si True, retourne exceptions au lieu de raise

        Returns:
            Liste de résultats
        """
        total = len(coros)
        completed = 0
        results = []

        semaphore = self._get_semaphore()

        async def _bounded_coro(coro, index):
            nonlocal completed
            async with semaphore:
                try:
                    result = await coro
                    completed += 1
                    if progress_callback:
                        progress_callback(completed, total)
                    return result
                except Exception as e:
                    completed += 1
                    if progress_callback:
                        progress_callback(completed, total)
                    if return_exceptions:
                        return e
                    raise

        bounded_coros = [_bounded_coro(coro, i) for i, coro in enumerate(coros)]
        results = await asyncio.gather(*bounded_coros, return_exceptions=False)
        return results

    async def map_async(
        self,
        func: Callable[[Any], Coroutine[Any, Any, T]],
        items: List[Any],
        return_exceptions: bool = True
    ) -> List[T]:
        """
        Map async sur une liste d'items.

        Args:
            func: Fonction async à appliquer
            items: Liste d'items
            return_exceptions: Si True, retourne exceptions au lieu de raise

        Returns:
            Liste de résultats
        """
        coros = [func(item) for item in items]
        return await self.execute_batch(coros, return_exceptions=return_exceptions)

    async def map_sync(
        self,
        func: Callable[[Any], T],
        items: List[Any]
    ) -> List[T]:
        """
        Map sync (dans thread pool) sur une liste d'items.

        Args:
            func: Fonction synchrone à appliquer
            items: Liste d'items

        Returns:
            Liste de résultats
        """
        loop = asyncio.get_running_loop()
        tasks = [
            loop.run_in_executor(self.thread_pool, func, item)
            for item in items
        ]
        return await asyncio.gather(*tasks)

    async def retry_async(
        self,
        coro_func: Callable[..., Coroutine[Any, Any, T]],
        max_retries: int = 3,
        delay: float = 1.0,
        backoff: float = 2.0,
        *args,
        **kwargs
    ) -> T:
        """
        Exécute une coroutine avec retry.

        Args:
            coro_func: Fonction qui retourne une coroutine
            max_retries: Nombre maximum de retries
            delay: Délai initial entre retries (secondes)
            backoff: Facteur de backoff
            *args, **kwargs: Arguments pour coro_func

        Returns:
            Résultat de la coroutine
        """
        current_delay = delay

        for attempt in range(max_retries + 1):
            try:
                return await coro_func(*args, **kwargs)
            except Exception as e:
                if attempt >= max_retries:
                    logger.error(f"All {max_retries} retries exhausted: {e}")
                    raise

                logger.warning(f"Retry {attempt + 1}/{max_retries} after error: {e}")
                await asyncio.sleep(current_delay)
                current_delay *= backoff

    async def race(
        self,
        coros: List[Coroutine[Any, Any, T]]
    ) -> T:
        """
        Exécute plusieurs coroutines en parallèle, retourne le premier résultat.

        Args:
            coros: Liste de coroutines

        Returns:
            Premier résultat disponible
        """
        tasks = [asyncio.create_task(coro) for coro in coros]

        done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)

        # Annuler les tâches restantes
        for task in pending:
            task.cancel()

        # Retourner le premier résultat
        return list(done)[0].result()

    def shutdown(self):
        """Arrête le executor et nettoie les ressources."""
        self.thread_pool.shutdown(wait=True)
        if self._loop and not self._loop.is_closed():
            self._loop.close()
        logger.info("Async Executor shutdown")

    def __enter__(self):
        """Context manager support."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager cleanup."""
        self.shutdown()


# Décorateurs utilitaires

def to_async(func: Callable[..., T]) -> Callable[..., Coroutine[Any, Any, T]]:
    """
    Décorateur pour convertir une fonction sync en async.

    Usage:
        @to_async
        def sync_function(x):
            return x * 2

        await sync_function(5)  # Exécuté dans thread pool
    """
    executor = AsyncExecutor()

    @functools.wraps(func)
    async def wrapper(*args, **kwargs):
        return await executor.run_sync_in_executor(func, *args, **kwargs)

    return wrapper


def to_sync(coro_func: Callable[..., Coroutine[Any, Any, T]]) -> Callable[..., T]:
    """
    Décorateur pour convertir une fonction async en sync.

    Usage:
        @to_sync
        async def async_function(x):
            await asyncio.sleep(1)
            return x * 2

        result = async_function(5)  # Exécuté de manière synchrone
    """
    executor = AsyncExecutor()

    @functools.wraps(coro_func)
    def wrapper(*args, **kwargs):
        coro = coro_func(*args, **kwargs)
        return executor.run_async_from_sync(coro)

    return wrapper


def async_cached(ttl_seconds: int = 60):
    """
    Décorateur de cache pour fonctions async.

    Args:
        ttl_seconds: Durée de vie du cache

    Usage:
        @async_cached(ttl_seconds=300)
        async def expensive_api_call(param):
            ...
    """
    cache = {}

    def decorator(coro_func):
        @functools.wraps(coro_func)
        async def wrapper(*args, **kwargs):
            # Créer clé de cache
            cache_key = str(args) + str(kwargs)

            # Vérifier cache
            if cache_key in cache:
                result, timestamp = cache[cache_key]
                if time.time() - timestamp < ttl_seconds:
                    logger.debug(f"Cache hit for {coro_func.__name__}")
                    return result

            # Exécuter et cacher
            result = await coro_func(*args, **kwargs)
            cache[cache_key] = (result, time.time())
            return result

        return wrapper

    return decorator


# Helpers pour migration progressive

async def migrate_sync_code_to_async(
    sync_func: Callable[..., T],
    *args,
    **kwargs
) -> T:
    """
    Helper pour migrer du code sync vers async progressivement.

    Usage:
        # Ancien code sync:
        result = old_sync_function(param)

        # Migration progressive:
        result = await migrate_sync_code_to_async(old_sync_function, param)
    """
    executor = AsyncExecutor()
    return await executor.run_sync_in_executor(sync_func, *args, **kwargs)


# Export
__all__ = [
    'AsyncExecutor',
    'to_async',
    'to_sync',
    'async_cached',
    'migrate_sync_code_to_async'
]
