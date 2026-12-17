"""Privacy-safe operational telemetry & observability metrics (zero PII, zero secrets)."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from typing import Any


class ObservabilityTracker:
    """In-memory operational counter and latency tracker safe for serverless and local runtimes."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._started_at = time.time()
        self._counters: dict[str, int] = defaultdict(int)
        self._latencies_ms: deque[float] = deque(maxlen=500)
        self._provider_stats: dict[str, dict[str, int]] = defaultdict(
            lambda: {"calls": 0, "success": 0, "fallback_or_error": 0}
        )

    def inc(self, metric: str, amount: int = 1) -> None:
        with self._lock:
            self._counters[metric] += amount

    def record_latency(self, duration_ms: float, status_code: int) -> None:
        with self._lock:
            self._counters["http_requests_total"] += 1
            if 400 <= status_code < 500:
                self._counters["http_4xx_total"] += 1
            elif status_code >= 500:
                self._counters["http_5xx_total"] += 1
            if status_code == 401 or status_code == 403:
                self._counters["auth_denied_total"] += 1
            self._latencies_ms.append(round(duration_ms, 2))

    def record_llm_call(self, provider: str, ok: bool) -> None:
        with self._lock:
            self._provider_stats[provider]["calls"] += 1
            if ok:
                self._provider_stats[provider]["success"] += 1
            else:
                self._provider_stats[provider]["fallback_or_error"] += 1

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            lats = sorted(self._latencies_ms)
            avg_ms = round(sum(lats) / len(lats), 2) if lats else 0.0
            p95_idx = min(len(lats) - 1, int(len(lats) * 0.95)) if lats else 0
            p95_ms = lats[p95_idx] if lats else 0.0
            return {
                "uptime_seconds": round(time.time() - self._started_at, 1),
                "counters": dict(self._counters),
                "latency_ms": {"samples": len(lats), "avg": avg_ms, "p95": p95_ms},
                "llm_providers": {k: dict(v) for k, v in self._provider_stats.items()},
                "storage_note": "In-memory per-instance telemetry (no paid external APM configured; contains zero PII/secrets).",
            }


metrics = ObservabilityTracker()
