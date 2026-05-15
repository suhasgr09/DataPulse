from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from ..models import AlertRecord, AnomalyResult, Baseline, Explanation, PipelineSnapshot


class BaseStorage(ABC):
    @abstractmethod
    def save_snapshot(self, snapshot: PipelineSnapshot) -> None:
        raise NotImplementedError()

    @abstractmethod
    def get_snapshots(self, pipeline_name: str, stage: str, stratum: str | None = None, days_back: int = 90) -> list[PipelineSnapshot]:
        raise NotImplementedError()

    @abstractmethod
    def save_baseline(self, baseline: Baseline) -> None:
        raise NotImplementedError()

    @abstractmethod
    def get_baseline(self, pipeline_name: str, stage: str, stratum: str) -> Baseline | None:
        raise NotImplementedError()

    @abstractmethod
    def save_anomaly_result(self, result: AnomalyResult) -> None:
        raise NotImplementedError()

    @abstractmethod
    def get_recent_anomalies(self, pipeline_name: str | None = None, hours_back: int = 24) -> list[AnomalyResult]:
        raise NotImplementedError()

    @abstractmethod
    def save_explanation(self, explanation: Explanation) -> None:
        raise NotImplementedError()

    @abstractmethod
    def get_explanation(self, anomaly_result_id: str) -> Explanation | None:
        raise NotImplementedError()

    @abstractmethod
    def save_alert_record(self, alert: AlertRecord) -> None:
        raise NotImplementedError()

    @abstractmethod
    def get_pipeline_names(self) -> list[str]:
        raise NotImplementedError()

    @abstractmethod
    def get_pipeline_stats(self, pipeline_name: str) -> dict[str, Any]:
        raise NotImplementedError()

    @abstractmethod
    def delete_pipeline_data(self, pipeline_name: str, stage: str | None = None) -> None:
        raise NotImplementedError()

    @abstractmethod
    def cleanup_old_data(self, retention_days: int = 90) -> None:
        raise NotImplementedError()
