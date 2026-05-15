from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any, Optional

import numpy as np
import scipy.stats

from ..models import Baseline, JasusPulseConfig, MetricStats, PipelineSnapshot

logger = logging.getLogger(__name__)


class BaselineEngine:
    def __init__(self, storage: Any, config: JasusPulseConfig):
        self.storage = storage
        self.config = config
        self.cusum_state: dict[str, float] = {}

    def update(self, snapshot: PipelineSnapshot) -> dict[str, Any]:
        self.storage.save_snapshot(snapshot)
        stratum = snapshot.temporal_context.stratum
        snapshots = self.storage.get_snapshots(snapshot.pipeline_name, snapshot.stage, stratum=stratum)
        values_by_metric: dict[str, list[float]] = {}

        for record in snapshots:
            for metric, value in record.metrics.items():
                if isinstance(value, (int, float)):
                    values_by_metric.setdefault(metric, []).append(float(value))

        per_metric_stats: dict[str, MetricStats] = {}
        drift_detected = False

        if len(snapshots) >= 3:
            for metric, values in values_by_metric.items():
                mean = float(np.mean(values))
                std = float(np.std(values, ddof=0)) if len(values) > 1 else 0.0
                p5 = float(np.percentile(values, 5))
                p95 = float(np.percentile(values, 95))
                trend_slope = float(scipy.stats.linregress(range(len(values)), values).slope) if len(values) >= 3 else 0.0
                per_metric_stats[metric] = MetricStats(
                    mean=mean,
                    std=std,
                    p5=p5,
                    p95=p95,
                    trend_slope=trend_slope,
                    observation_count=len(values),
                )

            relevant = ["row_count", "total_null_rate"]
            for metric in relevant:
                if metric in per_metric_stats and per_metric_stats[metric].std > 0:
                    key = f"{snapshot.pipeline_name}/{snapshot.stage}/{stratum}/{metric}"
                    latest = float(snapshot.metrics.get(metric, 0.0))
                    z = (latest - per_metric_stats[metric].mean) / per_metric_stats[metric].std
                    self.cusum_state[key] = self.cusum_state.get(key, 0.0) + z
                    if abs(self.cusum_state[key]) > 5:
                        drift_detected = True

        baseline = Baseline(
            pipeline_name=snapshot.pipeline_name,
            stage=snapshot.stage,
            stratum=stratum,
            per_metric_stats=per_metric_stats,
            training_count=len(snapshots),
            is_reliable=len(snapshots) >= 20,
            drift_detected=drift_detected,
        )
        self.storage.save_baseline(baseline)
        return {"updated": True, "training_count": len(snapshots), "drift_detected": drift_detected}

    def get_baseline(self, pipeline_name: str, stage: str, temporal_context: Any) -> Optional[Baseline]:
        baseline = self.storage.get_baseline(pipeline_name, stage, temporal_context.stratum)
        if baseline is None:
            return None
        if not baseline.is_reliable and getattr(self.config, "require_warm_baseline", False):
            return None
        return baseline

    def is_warm(self, pipeline_name: str) -> bool:
        count = self.storage.get_pipeline_stats(pipeline_name).get("total_runs", 0)
        return count >= self.config.warmup_runs

    def get_warmup_progress(self, pipeline_name: str) -> float:
        count = self.storage.get_pipeline_stats(pipeline_name).get("total_runs", 0)
        return min(count / self.config.warmup_runs, 1.0)

    def reset(self, pipeline_name: str, stage: str | None = None):
        self.storage.delete_pipeline_data(pipeline_name, stage=stage)
        logger.warning("Baseline reset for %s", pipeline_name)

    def get_all_pipelines(self) -> list[dict[str, Any]]:
        return self.storage.get_pipeline_names()
