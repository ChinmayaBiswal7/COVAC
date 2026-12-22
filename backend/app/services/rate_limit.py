"""Shared Redis/Upstash-REST (with in-memory fallback) rate limiter and daily per-user AI quota guard."""

from __future__ import annotations

import logging
import threading
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime, timezone
import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)


class HybridRateLimiter:
    """Sliding-window rate limiter & daily quota store backed by Redis or Upstash REST when configured."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._daily_counts: dict[str, int] = defaultdict(int)
        self._last_prune: float = 0.0
        self._redis = None
        self._redis_checked_at: float = 0.0
        self._rest_client: httpx.Client | None = None
        self._rest_url: str = ""
        self._rest_token: str = ""
        self._rest_checked: bool = False

    def _get_redis(self):
        settings = get_settings()
        if settings.is_testing:
            return None
        if self._redis is not None:
            return self._redis
        now = time.time()
        # Retry Redis after 30s if cold-start ping failed instead of latching permanently
        if self._redis_checked_at and (now - self._redis_checked_at) < 30.0:
            return None
        self._redis_checked_at = now
        url = settings.redis_url
        if not url:
            return None
        try:
            import redis

            client = redis.Redis.from_url(url, decode_responses=True, socket_timeout=1.5)
            client.ping()
            self._redis = client
        except Exception as exc:
            logger.warning("Redis unavailable (%s); checking Upstash REST / memory fallback", type(exc).__name__)
            self._redis = None
        return self._redis

    def _get_upstash_rest(self) -> tuple[httpx.Client | None, str, str]:
        settings = get_settings()
        if settings.is_testing:
            return None, "", ""
        if self._rest_checked:
            return self._rest_client, self._rest_url, self._rest_token
        self._rest_checked = True
        rest_url = (settings.upstash_redis_rest_url or "").strip().rstrip("/")
        rest_token = (settings.upstash_redis_rest_token or "").strip()
        if not rest_url or not rest_token:
            return None, "", ""
        self._rest_url = rest_url
        self._rest_token = rest_token
        self._rest_client = httpx.Client(
            timeout=httpx.Timeout(2.0, connect=1.0),
            headers={"Authorization": f"Bearer {rest_token}"},
        )
        return self._rest_client, self._rest_url, self._rest_token

    def allow(self, key: str, max_requests: int, window_seconds: int = 60) -> bool:
        r = self._get_redis()
        if r is not None:
            try:
                now = time.time()
                pipe = r.pipeline()
                rkey = f"rl:{key}"
                pipe.zremrangebyscore(rkey, 0, now - window_seconds)
                pipe.zadd(rkey, {f"{now}:{uuid.uuid4().hex[:8]}": now})
                pipe.zcard(rkey)
                pipe.expire(rkey, window_seconds + 5)
                _, _, count, _ = pipe.execute()
                return int(count) <= max_requests
            except Exception:
                pass

        rest_client, rest_url, _ = self._get_upstash_rest()
        if rest_client is not None:
            try:
                now = time.time()
                rkey = f"rl:{key}"
                resp = rest_client.post(
                    f"{rest_url}/pipeline",
                    json=[
                        ["ZREMRANGEBYSCORE", rkey, 0, now - window_seconds],
                        ["ZADD", rkey, now, f"{now}:{uuid.uuid4().hex[:8]}"],
                        ["ZCARD", rkey],
                        ["EXPIRE", rkey, window_seconds + 5],
                    ],
                )
                if resp.status_code == 200:
                    res = resp.json()
                    count = int(res[2]["result"])
                    return count <= max_requests
            except Exception:
                pass

        now = time.time()
        cutoff = now - window_seconds
        with self._lock:
            if (now - self._last_prune) > 60.0 or len(self._hits) > 2048:
                stale_keys = [k for k, dq in self._hits.items() if not dq or dq[-1] < cutoff]
                for sk in stale_keys:
                    self._hits.pop(sk, None)
                today_suffix = datetime.now(timezone.utc).strftime("%Y-%m-%d")
                old_days = [k for k in self._daily_counts if not k.endswith(today_suffix)]
                for ok in old_days:
                    self._daily_counts.pop(ok, None)
                self._last_prune = now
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
                r.expire(key, 86400 + 300)
                return count <= limit, max(0, limit - count)
            except Exception:
                pass

        rest_client, rest_url, _ = self._get_upstash_rest()
        if rest_client is not None:
            try:
                resp = rest_client.post(
                    f"{rest_url}/pipeline",
                    json=[
                        ["INCR", key],
                        ["EXPIRE", key, 86400 + 300],
                    ],
                )
                if resp.status_code == 200:
                    count = int(resp.json()[0]["result"])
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
