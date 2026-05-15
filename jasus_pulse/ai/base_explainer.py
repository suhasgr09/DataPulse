from __future__ import annotations

from abc import ABC, abstractmethod

from ..models import AnomalyResult, Explanation


class BaseExplainer(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        raise NotImplementedError()

    @abstractmethod
    def explain(self, anomaly_result: AnomalyResult, pipeline_metadata: dict | None = None) -> Explanation:
        raise NotImplementedError()
