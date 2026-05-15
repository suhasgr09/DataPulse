from __future__ import annotations

import logging
from typing import Any

from .base import BaseAlerter

logger = logging.getLogger(__name__)


class EmailAlerter(BaseAlerter):
    def send(self, anomaly_result: Any, explanation: Any, pipeline_name: str) -> None:
        logger.info("Email alert requested for %s but email delivery is not implemented.", pipeline_name)
