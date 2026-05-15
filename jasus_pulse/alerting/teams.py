from __future__ import annotations

import httpx
import logging
from typing import Any

from .base import BaseAlerter

logger = logging.getLogger(__name__)


class TeamsAlerter(BaseAlerter):
    def send(self, anomaly_result: Any, explanation: Any, pipeline_name: str) -> None:
        webhook = self.config.get("webhook_url")
        if not webhook:
            return
        payload = {"text": f"{pipeline_name} {anomaly_result.severity}: {explanation.summary}"}
        try:
            httpx.post(webhook, json=payload, timeout=10.0)
        except Exception as exc:
            logger.warning("Teams alert failed: %s", exc)
