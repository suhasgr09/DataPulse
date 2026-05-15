from __future__ import annotations

import logging
from typing import Any

from .base import BaseAlerter
from .email import EmailAlerter
from .pagerduty import PagerDutyAlerter
from .slack import SlackAlerter
from .teams import TeamsAlerter
from .webhook import WebhookAlerter

logger = logging.getLogger(__name__)

__all__ = [
    "BaseAlerter",
    "SlackAlerter",
    "TeamsAlerter",
    "PagerDutyAlerter",
    "WebhookAlerter",
    "EmailAlerter",
    "AlertRouter",
]

_ALERTER_MAP = {
    "slack": SlackAlerter,
    "teams": TeamsAlerter,
    "pagerduty": PagerDutyAlerter,
    "webhook": WebhookAlerter,
    "email": EmailAlerter,
}


class AlertRouter:
    def __init__(self, config: Any, storage: Any):
        self.config = config
        self.storage = storage
        self.alerters: list[BaseAlerter] = []
        for channel_cfg in config.alerting_channels:
            channel_type = channel_cfg.get("type", "")
            cls = _ALERTER_MAP.get(channel_type)
            if cls:
                self.alerters.append(cls(channel_cfg))

    def route(self, anomaly_result: Any, explanation: Any) -> None:
        if anomaly_result.severity == "NORMAL":
            return
        from ..models import AlertRecord
        for alerter in self.alerters:
            try:
                alerter.send(anomaly_result, explanation, anomaly_result.pipeline_name)
                alert = AlertRecord(
                    pipeline_name=anomaly_result.pipeline_name,
                    severity=anomaly_result.severity,
                    channel=type(alerter).__name__,
                )
                self.storage.save_alert_record(alert)
            except Exception as exc:
                logger.warning("Alert via %s failed: %s", type(alerter).__name__, exc)
