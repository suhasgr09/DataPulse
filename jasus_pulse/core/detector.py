from __future__ import annotations

import math
from typing import Any

from ..models import AnomalyResult, Baseline, JasusPulseConfig, MetricDeviation, PipelineSnapshot


class AnomalyDetector:
    DEFAULT_WEIGHTS = {
        "row_count": 0.30,
        "total_null_rate": 0.20,
        "duration_seconds": 0.15,
        "error_count": 0.15,
        "schema_hash": 0.10,
        "rejection_count": 0.10,
    }

    def __init__(self, config: JasusPulseConfig):
        self.config = config

    def score(self, snapshot: PipelineSnapshot, baseline: Baseline) -> AnomalyResult:
        if baseline is None or not baseline.is_reliable:
            return AnomalyResult(
                pipeline_name=snapshot.pipeline_name,
                stage=snapshot.stage,
                composite_score=0.0,
                severity="NORMAL",
                per_metric_scores={},
                top_contributors=[],
                baseline_reliable=False,
                warmup_progress=baseline.warmup_progress if baseline else 0.0,
            )

        per_metric_scores: dict[str, float] = {}
        deviations: list[MetricDeviation] = []

        for metric, current in snapshot.metrics.items():
            if metric in baseline.per_metric_stats and isinstance(current, (int, float)):
                stats = baseline.per_metric_stats[metric]
                z = (float(current) - stats.mean) / stats.std if stats.std > 0 else 0.0
                z_clipped = max(-5.0, min(5.0, z))
                score = self._sigmoid_score(z_clipped)
                direction = "above" if z > 0.1 else "below" if z < -0.1 else "unchanged"
                deviation_pct = ((float(current) - stats.mean) / stats.mean * 100.0) if stats.mean else 0.0
                per_metric_scores[metric] = score
                deviations.append(MetricDeviation(
                    metric_name=metric,
                    current_value=float(current),
                    baseline_mean=stats.mean,
                    baseline_std=stats.std,
                    deviation_pct=deviation_pct,
                    z_score=z,
                    direction=direction,
                ))

        if snapshot.metrics.get("schema_hash") and baseline.per_metric_stats.get("schema_hash"):
            if snapshot.metrics["schema_hash"] != baseline.per_metric_stats["schema_hash"].mean:
                per_metric_scores["schema_hash"] = 0.9

        weights = self.DEFAULT_WEIGHTS.copy()
        pipeline_weights = self.config.pipeline_overrides.get(snapshot.pipeline_name, {}).get("metric_weights", {})
        weights.update(pipeline_weights)

        total_weight = 0.0
        weighted_score = 0.0
        for metric, score in per_metric_scores.items():
            weight = weights.get(metric, 0.0)
            weighted_score += score * weight
            total_weight += weight

        composite_score = weighted_score / total_weight if total_weight else 0.0
        thresholds = self.config.get_sensitivity_thresholds(self.config.get_pipeline_sensitivity(snapshot.pipeline_name))
        severity = "NORMAL"
        if composite_score >= thresholds["critical_threshold"]:
            severity = "CRITICAL"
        elif composite_score >= thresholds["warning_threshold"]:
            severity = "WARNING"

        deviations.sort(key=lambda d: per_metric_scores.get(d.metric_name, 0.0), reverse=True)
        top = deviations[:3]
        is_novel = True

        return AnomalyResult(
            pipeline_name=snapshot.pipeline_name,
            stage=snapshot.stage,
            composite_score=composite_score,
            severity=severity,
            per_metric_scores=per_metric_scores,
            top_contributors=top,
            is_novel=is_novel,
            baseline_reliable=True,
            warmup_progress=baseline.warmup_progress,
        )

    def _sigmoid_score(self, z: float) -> float:
        return 1.0 / (1.0 + math.exp(-2.0 * (abs(z) - 2.0)))
