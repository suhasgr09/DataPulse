from __future__ import annotations

import time
from abc import ABC, abstractmethod
from collections import deque
from typing import Any


class BaseAlerter(ABC):
    def __init__(self, config: dict[str, Any]):
        self.config = config
        self.sent_history: dict[str, deque[float]] = {}

    @abstractmethod
    def send(self, anomaly_result: Any, explanation: Any, pipeline_name: str) -> None:
        raise NotImplementedError()

    def _is_rate_limited(self, pipeline_name: str) -> bool:
        now = time.time()
        max_per_hour = self.config.get("rate_limit", {}).get("max_alerts_per_hour", 10)
        cooldown = self.config.get("rate_limit", {}).get("cooldown_minutes", 30) * 60
        queue = self.sent_history.setdefault(pipeline_name, deque())
        while queue and now - queue[0] > 3600:
            queue.popleft()
        if queue and now - queue[-1] < cooldown:
            return True
        if len(queue) >= max_per_hour:
            return True
        queue.append(now)
        return False

    def _format_severity_emoji(self, severity: str) -> str:
        return {"CRITICAL": "🔴", "WARNING": "🟡", "NORMAL": "🟢"}.get(severity, "⚪")
