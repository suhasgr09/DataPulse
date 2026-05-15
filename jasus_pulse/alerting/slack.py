from __future__ import annotations

import json
import logging
from typing import Any

import httpx

from .base import BaseAlerter

logger = logging.getLogger(__name__)


class SlackAlerter(BaseAlerter):
    def send(self, anomaly_result: Any, explanation: Any, pipeline_name: str) -> None:
        webhook = self.config.get("webhook_url")
        if not webhook:
            return
        payload = {
            "blocks": [
                {"type": "section", "text": {"type": "mrkdwn", "text": f"{self._format_severity_emoji(anomaly_result.severity)} {anomaly_result.severity} — {pipeline_name}/{anomaly_result.stage}"}},
                {"type": "section", "text": {"type": "mrkdwn", "text": explanation.summary}},
            ],
        }
        try:
            httpx.post(webhook, json=payload, timeout=10.0)
        except Exception as exc:
            logger.warning("Slack alert failed: %s", exc)
