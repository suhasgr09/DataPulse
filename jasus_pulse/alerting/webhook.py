from __future__ import annotations

import httpx
import logging
import time
from typing import Any

from .base import BaseAlerter

logger = logging.getLogger(__name__)


class WebhookAlerter(BaseAlerter):
    def send(self, anomaly_result: Any, explanation: Any, pipeline_name: str) -> None:
        url = self.config.get("url")
        headers = self.config.get("headers", {})
        if not url:
            return
        payload = {
            "anomaly_result": anomaly_result.__dict__,
            "explanation": explanation.__dict__,
        }
        backoff = 1.0
        for attempt in range(3):
            try:
                httpx.post(url, json=payload, headers=headers, timeout=10.0)
                return
            except Exception as exc:
                logger.warning("Webhook alert failed attempt %s: %s", attempt + 1, exc)
                time.sleep(backoff)
                backoff *= 2
