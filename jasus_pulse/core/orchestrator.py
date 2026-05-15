from __future__ import annotations

import logging
import time
from typing import Any

from .collector import MetricCollector
from .baseline import BaselineEngine
from .detector import AnomalyDetector
from ..config import JasusPulseConfig
from ..models import AnomalyResult, Explanation, PipelineSnapshot
from ..storage.sqlite import SQLiteStorage
from ..ai import get_explainer
from ..alerting import AlertRouter

logger = logging.getLogger(__name__)


class JasusPulseClient:
    def __init__(self, config_path: str | None = None, pipeline_name: str | None = None):
        self.config = JasusPulseConfig.load(config_path)
        self.pipeline_name = pipeline_name
        self.storage = SQLiteStorage(self.config.storage_path)
        self.collector = MetricCollector(self.config)
        self.baseline_engine = BaselineEngine(self.storage, self.config)
        self.anomaly_detector = AnomalyDetector(self.config)
        self.explainer = get_explainer(self.config.ai_provider, self.config)
        self.alert_router = AlertRouter(self.config, self.storage)
        self._start_times: dict[str, float] = {}

    def record(self, pipeline_name: str | None = None, stage: str = "full", df: Any = None, **metrics: Any) -> AnomalyResult:
        name = pipeline_name or self.pipeline_name or "default"

        if df is not None:
            snapshot = self.collector.collect_from_dataframe(df, name, stage)
        else:
            snapshot = self.collector.collect(name, stage, **metrics)

        self.baseline_engine.update(snapshot)

        baseline = self.baseline_engine.get_baseline(name, stage, snapshot.temporal_context)
        result = self.anomaly_detector.score(snapshot, baseline)

        recent = self.storage.get_recent_anomalies(name, hours_back=72)
        current_combo = frozenset(d.metric_name for d in result.top_contributors[:3])
        past_combos = [frozenset(d.metric_name for d in r.top_contributors[:3]) for r in recent]
        result.is_novel = bool(current_combo) and current_combo not in past_combos

        if result.is_anomaly:
            try:
                explanation = self.explainer.explain(result)
                self.storage.save_explanation(explanation)
            except Exception as exc:
                logger.warning("Explainer failed: %s", exc)
                explanation = None
            self.alert_router.route(result, explanation)

        self.storage.save_anomaly_result(result)
        return result

    def pipeline_start(self, pipeline_name: str | None = None, **metadata: Any) -> None:
        name = pipeline_name or self.pipeline_name or "default"
        self._start_times[name] = time.time()

    def pipeline_end(self, pipeline_name: str | None = None, output: Any = None, **metrics: Any) -> AnomalyResult:
        name = pipeline_name or self.pipeline_name or "default"
        start = self._start_times.get(name)
        if start:
            metrics["duration_seconds"] = time.time() - start
        import pandas as pd
        if isinstance(output, pd.DataFrame):
            return self.record(name, df=output, **metrics)
        return self.record(name, **metrics)

    def monitor(self, pipeline_name: str | None = None, stage: str = "full", key_columns: list[str] | None = None, sensitivity: str | None = None):
        def decorator(fn):
            def wrapper(*args: Any, **kwargs: Any):
                import pandas as pd
                name = pipeline_name or self.pipeline_name or "default"
                self.pipeline_start(name)
                t0 = time.time()
                try:
                    result_data = fn(*args, **kwargs)
                except Exception as exc:
                    self.record(name, stage=stage, error_count=1, duration_seconds=time.time() - t0)
                    raise
                if isinstance(result_data, pd.DataFrame):
                    return self.record(name, stage, df=result_data)
                return self.record(name, stage, duration_seconds=time.time() - t0)
            return wrapper
        return decorator

    def get_status(self) -> dict[str, Any]:
        status: dict[str, Any] = {}
        for name in self.storage.get_pipeline_names():
            stats = self.storage.get_pipeline_stats(name)
            recent = self.storage.get_recent_anomalies(name, hours_back=24)
            status[name] = {
                **stats,
                "recent_anomaly_count": len(recent),
                "is_warm": self.baseline_engine.is_warm(name),
                "warmup_progress": self.baseline_engine.get_warmup_progress(name),
            }
        return status


class JasusPulse:
    def __init__(self, config_path: str | None = None, pipeline_name: str | None = None):
        self._client = JasusPulseClient(config_path=config_path, pipeline_name=pipeline_name)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def monitor(self, pipeline_name: str | None = None, stage: str = "full", key_columns: list[str] | None = None, sensitivity: str | None = None):
        return self._client.monitor(pipeline_name=pipeline_name, stage=stage, key_columns=key_columns, sensitivity=sensitivity)


def monitor(pipeline_name: str | None = None, stage: str = "full", key_columns: list[str] | None = None, sensitivity: str | None = None):
    """Convenience decorator function that creates a default JasusPulseClient."""
    client = JasusPulseClient()
    return client.monitor(pipeline_name=pipeline_name, stage=stage, key_columns=key_columns, sensitivity=sensitivity)
