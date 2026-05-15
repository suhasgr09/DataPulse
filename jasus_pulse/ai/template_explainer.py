from __future__ import annotations

from .base_explainer import BaseExplainer
from ..models import AnomalyResult, Explanation


class TemplateExplainer(BaseExplainer):
    @property
    def name(self) -> str:
        return "template"

    def explain(self, anomaly_result: AnomalyResult, pipeline_metadata: dict | None = None) -> Explanation:
        top = anomaly_result.top_contributors[0] if anomaly_result.top_contributors else None
        if top is None:
            summary = f"Anomaly detected in {anomaly_result.pipeline_name} at stage {anomaly_result.stage}. Score: {anomaly_result.composite_score:.2f}."
            suggested_action = "Review pipeline logs for the last run."
        else:
            direction_word = "above" if top.direction == "above" else "below"
            pct = abs(top.deviation_pct)
            summary = (
                f"{top.metric_name} is {pct:.0f}% {direction_word} baseline "
                f"({top.current_value:.0f} vs baseline {top.baseline_mean:.0f}). "
                f"Composite anomaly score: {anomaly_result.composite_score:.2f} ({anomaly_result.severity})."
            )
            suggested_action = (
                f"Check {anomaly_result.stage} stage of {anomaly_result.pipeline_name} pipeline. "
                f"Verify source data for {top.metric_name} field."
            )
        return Explanation(
            anomaly_result_id=anomaly_result.result_id,
            summary=summary,
            primary_issue=top.metric_name if top else "anomaly detected",
            suggested_action=suggested_action,
            confidence=0.5,
            source="template",
        )
