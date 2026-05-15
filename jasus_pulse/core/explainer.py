from __future__ import annotations

from ..models import AnomalyResult, Explanation


class ExplainerRouter:
    def explain(self, anomaly_result: AnomalyResult, pipeline_metadata: dict | None = None) -> Explanation:
        raise NotImplementedError()
