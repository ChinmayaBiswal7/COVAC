"""Shared Redis-backed (with in-memory fallback) rate limiter and daily per-user AI quota guard."""

from __future__ import annotations

import logging
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timezone

from app.config import get_settings

logger = logging.getLogger(__name__)


class HybridRateLimiter:
    """Sliding-window rate limiter & daily quota store backed by Redis when REDIS_URL is configured."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._daily_counts: dict[str, int] = defaultdict(int)
        self._redis = None
        self._redis_checked = False

    def _get_redis(self):
        if self._redis_checked:
            return self._redis
        self._redis_checked = True
        url = get_settings().redis_url
        if not url:
            return None
        try:
            import redis

            client = redis.Redis.from_url(url, decode_responses=True, socket_timeout=1.5)
            client.ping()
            self._redis = client
        except Exception as exc:
            logger.warning("Redis unavailable (%s); falling back to local memory limiter", type(exc).__name__)
            self._redis = None
        return self._redis

    def allow(self, key: str, max_requests: int, window_seconds: int = 60) -> bool:
        r = self._get_redis()
        if r is not None:
            try:
                now = time.time()
                pipe = r.pipeline()
                rkey = f"rl:{key}"
                pipe.zremrangebyscore(rkey, 0, now - window_seconds)
                pipe.zadd(rkey, {f"{now}:{threading.get_ident()}": now})
                pipe.zcard(rkey)
                pipe.expire(rkey, window_seconds + 5)
                _, _, count, _ = pipe.execute()
                return int(count) <= max_requests
            except Exception:
                pass

        now = time.time()
        cutoff = now - window_seconds
        with self._lock:
            q = self._hits[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= max_requests:
                return False
            q.append(now)
            return True

    def consume_daily_quota(self, user_id: str, limit: int) -> tuple[bool, int]:
        """Increment and check daily AI turn allowance for `user_id`."""
        day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        key = f"ai_daily:{user_id}:{day}"
        r = self._get_redis()
        if r is not None:
            try:
                count = int(r.incr(key))
                if count == 1:
                    r.expire(key, 86400 + 300)
                return count <= limit, max(0, limit - count)
            except Exception:
                pass

        with self._lock:
            self._daily_counts[key] += 1
            count = self._daily_counts[key]
            return count <= limit, max(0, limit - count)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()
            self._daily_counts.clear()


rate_limiter = HybridRateLimiter()
