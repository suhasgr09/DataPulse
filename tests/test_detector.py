from __future__ import annotations

import pandas as pd
import pytest

from jasus_pulse.core.collector import MetricCollector
from jasus_pulse.core.detector import AnomalyDetector
from jasus_pulse.models import Baseline, MetricStats


def _make_baseline(mean: float = 100.0, std: float = 5.0, training_count: int = 25) -> Baseline:
    stats = MetricStats(mean=mean, std=std, p5=mean - 2 * std, p95=mean + 2 * std, trend_slope=0.0, observation_count=training_count)
    return Baseline(
        pipeline_name="test",
        stage="full",
        stratum="0_2",
        per_metric_stats={"row_count": stats},
        training_count=training_count,
        is_reliable=True,
    )


def _make_snapshot(collector: MetricCollector, row_count: float):
    from jasus_pulse.models import PipelineSnapshot, TemporalContext
    from datetime import datetime
    ts = datetime.utcnow()
    return PipelineSnapshot(
        pipeline_name="test",
        stage="full",
        timestamp=ts,
        temporal_context=TemporalContext.from_timestamp(ts),
        metrics={"row_count": row_count},
    )


def test_normal_behavior_scores_low(detector, collector):
    baseline = _make_baseline(mean=100.0, std=5.0)
    snap = _make_snapshot(collector, 100.0)
    result = detector.score(snap, baseline)
    assert result.composite_score < 0.3
    assert result.severity == "NORMAL"


def test_large_deviation_scores_critical(detector, collector):
    baseline = _make_baseline(mean=100.0, std=5.0)
    snap = _make_snapshot(collector, 500.0)  # 80 std deviations away
    result = detector.score(snap, baseline)
    assert result.composite_score > 0.75
    assert result.severity == "CRITICAL"


def test_medium_deviation_warning(detector, collector):
    baseline = _make_baseline(mean=100.0, std=5.0)
    snap = _make_snapshot(collector, 115.0)  # 3 std deviations
    result = detector.score(snap, baseline)
    assert result.severity in ("WARNING", "CRITICAL")


def test_unreliable_baseline_returns_normal(detector, collector):
    baseline = _make_baseline(training_count=5)
    baseline.is_reliable = False
    snap = _make_snapshot(collector, 999.0)
    result = detector.score(snap, baseline)
    assert result.severity == "NORMAL"
    assert result.baseline_reliable is False


def test_none_baseline_returns_normal(detector, collector):
    snap = _make_snapshot(collector, 999.0)
    result = detector.score(snap, None)
    assert result.severity == "NORMAL"
    assert result.baseline_reliable is False


def test_schema_change_detected(detector, collector):
    from jasus_pulse.models import PipelineSnapshot, TemporalContext, MetricStats
    from datetime import datetime

    ts = datetime.utcnow()
    snap = PipelineSnapshot(
        pipeline_name="test",
        stage="full",
        timestamp=ts,
        temporal_context=TemporalContext.from_timestamp(ts),
        metrics={"row_count": 100.0, "schema_hash": "new_hash_abc"},
    )

    row_stats = MetricStats(mean=100.0, std=1.0, p5=98.0, p95=102.0, trend_slope=0.0, observation_count=25)
    # Store schema_hash as a MetricStats with mean = 0 (non-matching)
    hash_stats = MetricStats(mean=0.0, std=0.0, p5=0.0, p95=0.0, trend_slope=0.0, observation_count=25)
    baseline = Baseline(
        pipeline_name="test",
        stage="full",
        stratum="0_2",
        per_metric_stats={"row_count": row_stats, "schema_hash": hash_stats},
        training_count=25,
        is_reliable=True,
    )

    result = detector.score(snap, baseline)
    assert result.per_metric_scores.get("schema_hash", 0.0) > 0.5


def test_top_contributors_sorted_descending(detector, collector):
    from jasus_pulse.models import PipelineSnapshot, TemporalContext, MetricStats
    from datetime import datetime

    ts = datetime.utcnow()
    snap = PipelineSnapshot(
        pipeline_name="test",
        stage="full",
        timestamp=ts,
        temporal_context=TemporalContext.from_timestamp(ts),
        metrics={"row_count": 500.0, "total_null_rate": 0.9},
    )

    rc_stats = MetricStats(mean=100.0, std=5.0, p5=90.0, p95=110.0, trend_slope=0.0, observation_count=25)
    nr_stats = MetricStats(mean=0.01, std=0.005, p5=0.005, p95=0.015, trend_slope=0.0, observation_count=25)
    baseline = Baseline(
        pipeline_name="test",
        stage="full",
        stratum="0_2",
        per_metric_stats={"row_count": rc_stats, "total_null_rate": nr_stats},
        training_count=25,
        is_reliable=True,
    )

    result = detector.score(snap, baseline)
    scores = [result.per_metric_scores.get(c.metric_name, 0.0) for c in result.top_contributors]
    assert scores == sorted(scores, reverse=True)
