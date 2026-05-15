from __future__ import annotations

import json
import logging
import os
from typing import Any

from .base_explainer import BaseExplainer
from ..models import AnomalyResult, Explanation

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """
You are a data pipeline reliability engineer analyzing an anomaly alert.
Respond with JSON only: {"summary": "...", "primary_issue": "...", "suggested_action": "...", "confidence": 0.0-1.0}
Use only numeric values that appear in the provided input data.
"""


class OpenAIExplainer(BaseExplainer):
    def __init__(self, api_key: str | None = None, model: str = "gpt-4.1"):
        self.model = model
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.client = None
        if self.api_key:
            try:
                from openai import OpenAI
                self.client = OpenAI(api_key=self.api_key)
            except ImportError:
                logger.warning("openai package not installed — pip install openai")

    @property
    def name(self) -> str:
        return "openai"

    def explain(self, anomaly_result: AnomalyResult, pipeline_metadata: dict | None = None) -> Explanation:
        if not self.client:
            raise RuntimeError("OpenAI client not initialized — set OPENAI_API_KEY and pip install openai")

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

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                max_tokens=500,
                messages=[
                    {"role": "system", "content": _SYSTEM_PROMPT},
                    {"role": "user", "content": json.dumps(message)},
                ],
            )
            raw = response.choices[0].message.content or ""
            parsed = json.loads(raw)
            return Explanation(
                anomaly_result_id=anomaly_result.result_id,
                summary=parsed["summary"],
                primary_issue=parsed["primary_issue"],
                suggested_action=parsed["suggested_action"],
                confidence=float(parsed.get("confidence", 0.5)),
                source="openai",
            )
        except Exception as exc:
            logger.warning("OpenAI explain failed: %s", exc)
            from .template_explainer import TemplateExplainer
            return TemplateExplainer().explain(anomaly_result, pipeline_metadata)
