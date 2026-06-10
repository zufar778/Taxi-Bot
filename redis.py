# pyrefly: ignore [missing-import]
import redis.asyncio as aioredis
import logging
from app.config import settings

logger = logging.getLogger(__name__)

class RedisService:
    def __init__(self, redis_url: str):
        self.client = aioredis.from_url(
            redis_url,
            decode_responses=True,
            socket_connect_timeout=0.5,
            socket_timeout=0.5
        )
        self._local_cache = {}
        self._redis_available = True

    async def set_active_trip(self, driver_id: int, trip_id: int):
        """Map driver to their active trip ID"""
        if self._redis_available:
            try:
                await self.client.set(f"driver:active:{driver_id}", str(trip_id))
                return
            except Exception as e:
                logger.warning(f"Redis connection failed, falling back to local memory: {e}")
                self._redis_available = False
        self._local_cache[f"driver:active:{driver_id}"] = str(trip_id)

    async def get_active_trip(self, driver_id: int) -> int | None:
        """Get active trip ID of driver if exists"""
        if self._redis_available:
            try:
                val = await self.client.get(f"driver:active:{driver_id}")
                return int(val) if val else None
            except Exception as e:
                logger.warning(f"Redis connection failed, falling back to local memory: {e}")
                self._redis_available = False
        val = self._local_cache.get(f"driver:active:{driver_id}")
        return int(val) if val else None

    async def clear_active_trip(self, driver_id: int):
        """Remove active trip mapping for driver"""
        if self._redis_available:
            try:
                await self.client.delete(f"driver:active:{driver_id}")
                return
            except Exception as e:
                logger.warning(f"Redis connection failed, falling back to local memory: {e}")
                self._redis_available = False
        self._local_cache.pop(f"driver:active:{driver_id}", None)

    async def set_order_message(self, order_id: int, message_id: int):
        key = f"order:msg:{order_id}"
        if self._redis_available:
            try:
                await self.client.set(key, str(message_id))
                return
            except Exception as e:
                logger.warning(f"Redis connection failed, falling back to local memory: {e}")
                self._redis_available = False
        self._local_cache[key] = str(message_id)

    async def get_order_message(self, order_id: int) -> int | None:
        key = f"order:msg:{order_id}"
        if self._redis_available:
            try:
                val = await self.client.get(key)
                return int(val) if val else None
            except Exception as e:
                logger.warning(f"Redis connection failed, falling back to local memory: {e}")
                self._redis_available = False
        val = self._local_cache.get(key)
        return int(val) if val else None

    async def clear_order_message(self, order_id: int):
        key = f"order:msg:{order_id}"
        if self._redis_available:
            try:
                await self.client.delete(key)
                return
            except Exception as e:
                logger.warning(f"Redis connection failed, falling back to local memory: {e}")
                self._redis_available = False
        self._local_cache.pop(key, None)

    async def set_departed_message(self, order_id: int, message_id: int):
        key = f"departed:msg:{order_id}"
        if self._redis_available:
            try:
                await self.client.set(key, str(message_id))
                return
            except Exception as e:
                logger.warning(f"Redis connection failed, falling back to local memory: {e}")
                self._redis_available = False
        self._local_cache[key] = str(message_id)

    async def get_departed_message(self, order_id: int) -> int | None:
        key = f"departed:msg:{order_id}"
        if self._redis_available:
            try:
                val = await self.client.get(key)
                return int(val) if val else None
            except Exception as e:
                logger.warning(f"Redis connection failed, falling back to local memory: {e}")
                self._redis_available = False
        val = self._local_cache.get(key)
        return int(val) if val else None

    async def clear_departed_message(self, order_id: int):
        key = f"departed:msg:{order_id}"
        if self._redis_available:
            try:
                await self.client.delete(key)
                return
            except Exception as e:
                logger.warning(f"Redis connection failed, falling back to local memory: {e}")
                self._redis_available = False
        self._local_cache.pop(key, None)

    async def close(self):
        try:
            await self.client.close()
        except Exception:
            pass

redis_service = RedisService(settings.REDIS_URL)

