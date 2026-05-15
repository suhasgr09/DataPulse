from __future__ import annotations

import json
import logging
import os
import re
from typing import Any

from anthropic import Anthropic

from .base_explainer import BaseExplainer
from ..models import AnomalyResult, Explanation

logger = logging.getLogger(__name__)


class ClaudeExplainer(BaseExplainer):
    SYSTEM_PROMPT = """
You are a data pipeline reliability engineer analyzing an anomaly alert.
Respond with JSON only: {"summary": "...", "primary_issue": "...", "suggested_action": "...", "confidence": 0.0-1.0}
Use only numeric values that appear in the provided input data.
"""

    def __init__(self, api_key: str | None = None, model: str = "claude-sonnet-4-6"):
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
        self.model = model
        self.client = Anthropic(api_key=self.api_key) if self.api_key else None

    @property
    def name(self) -> str:
        return "claude"

    def explain(self, anomaly_result: AnomalyResult, pipeline_metadata: dict | None = None) -> Explanation:
        if not self.client:
            raise RuntimeError("Anthropic client not initialized — set ANTHROPIC_API_KEY")

        message = {
            "pipeline_name": anomaly_result.pipeline_name,
            "stage": anomaly_result.stage,
            "severity": anomaly_result.severity,
            "composite_score": anomaly_result.composite_score,
            "top_contributors": [
                {
                    "metric": c.metric_name,
                    "current_value": c.current_value,
                    "baseline_mean": c.baseline_mean,
                    "deviation_pct": c.deviation_pct,
                    "direction": c.direction,
                }
                for c in anomaly_result.top_contributors
            ],
        }
        allowed_numbers = self._extract_input_numbers(message)

        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=1000,
                system=self.SYSTEM_PROMPT,
                messages=[{"role": "user", "content": json.dumps(message)}],
            )
            raw = response.content[0].text

            if not self._validate_numbers(raw, allowed_numbers):
                correction = (
                    "Your previous response contained numbers not present in the input data. "
                    "Please revise using only numbers from the provided metrics."
                )
                response2 = self.client.messages.create(
                    model=self.model,
                    max_tokens=1000,
                    system=self.SYSTEM_PROMPT,
                    messages=[
                        {"role": "user", "content": json.dumps(message)},
                        {"role": "assistant", "content": raw},
                        {"role": "user", "content": correction},
                    ],
                )
                raw = response2.content[0].text
                if not self._validate_numbers(raw, allowed_numbers):
                    from .template_explainer import TemplateExplainer
                    return TemplateExplainer().explain(anomaly_result, pipeline_metadata)

            parsed = json.loads(raw)
            return Explanation(
                anomaly_result_id=anomaly_result.result_id,
                summary=parsed["summary"],
                primary_issue=parsed["primary_issue"],
                suggested_action=parsed["suggested_action"],
                confidence=float(parsed.get("confidence", 0.5)),
                source="claude",
            )
        except Exception as exc:
            logger.warning("Claude explain failed: %s", exc)
            raise

    def _extract_input_numbers(self, obj: Any) -> set[float]:
        nums: set[float] = set()

        def _walk(o: Any) -> None:
            if isinstance(o, (int, float)) and not isinstance(o, bool):
                nums.add(round(abs(float(o)), 2))
            elif isinstance(o, dict):
                for v in o.values():
                    _walk(v)
            elif isinstance(o, list):
                for v in o:
                    _walk(v)

        _walk(obj)
        return nums

    def _validate_numbers(self, text: str, allowed: set[float]) -> bool:
        for match in re.findall(r'\b\d+(?:\.\d+)?\b', text):
            n = round(float(match), 2)
            if n <= 1.0:
                continue
            if not any(abs(n - a) <= max(abs(a) * 0.02, 0.5) for a in allowed):
                return False
        return True
