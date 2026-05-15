from __future__ import annotations

import httpx
import logging
from datetime import datetime
from typing import Any

from .base import BaseAlerter

logger = logging.getLogger(__name__)


class PagerDutyAlerter(BaseAlerter):
    def send(self, anomaly_result: Any, explanation: Any, pipeline_name: str) -> None:
        if anomaly_result.severity != "CRITICAL":
            return
        routing_key = self.config.get("routing_key")
        if not routing_key:
            return
        payload = {
            "routing_key": routing_key,
            "event_action": "trigger",
            "payload": {
                "summary": explanation.primary_issue,
                "severity": "critical",
                "source": pipeline_name,
                "custom_details": {m.metric_name: m.current_value for m in anomaly_result.top_contributors},
            },
        }
        try:
            httpx.post("https://events.pagerduty.com/v2/enqueue", json=payload, timeout=10.0)
        except Exception as exc:
            logger.warning("PagerDuty alert failed: %s", exc)
