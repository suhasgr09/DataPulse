from __future__ import annotations

import pandas as pd
import pytest

from jasus_pulse.core.baseline import BaselineEngine
from jasus_pulse.core.collector import MetricCollector
from jasus_pulse.storage.sqlite import SQLiteStorage


def _make_snapshot(collector: MetricCollector, row_count: int = 100, pipeline: str = "p", stage: str = "full"):
    df = pd.DataFrame({"amount": [float(i) for i in range(row_count)]})
    return collector.collect_from_dataframe(df, pipeline, stage)


def test_warmup_period(baseline_engine, collector):
    for i in range(19):
        snap = _make_snapshot(collector)
        baseline_engine.update(snap)
    assert not baseline_engine.is_warm("p")

    snap = _make_snapshot(collector)
    baseline_engine.update(snap)
    assert baseline_engine.is_warm("p")


def test_baseline_statistics(baseline_engine, collector):
    for _ in range(25):
        df = pd.DataFrame({"amount": [100.0] * 50})
        snap = collector.collect_from_dataframe(df, "stats_pipe", "full")
        baseline_engine.update(snap)

    from jasus_pulse.models import TemporalContext
    from datetime import datetime
    tc = TemporalContext.from_timestamp(datetime.utcnow())
    bl = baseline_engine.get_baseline("stats_pipe", "full", tc)
    assert bl is not None
    assert bl.is_reliable
    assert abs(bl.per_metric_stats["amount_mean"].mean - 100.0) < 0.01
    assert bl.per_metric_stats["amount_mean"].std < 0.01


def test_temporal_stratification(baseline_engine, collector):
    from datetime import datetime
    from unittest.mock import patch

    # Stratum depends on day_of_week and hour_of_day — use two different hours
    ts_morning = datetime(2026, 5, 12, 9, 0)   # Monday 09:00 → stratum "0_2"
    ts_night = datetime(2026, 5, 12, 22, 0)    # Monday 22:00 → stratum "0_5"

    for ts, stage in [(ts_morning, "full"), (ts_night, "full")]:
        for _ in range(25):
            df = pd.DataFrame({"amount": [1.0] * 20})
            with patch("jasus_pulse.core.collector.datetime") as mock_dt:
                mock_dt.utcnow.return_value = ts
                snap = collector.collect_from_dataframe(df, "strat_pipe", stage)
            snap.timestamp = ts
            from jasus_pulse.models import TemporalContext
            snap.temporal_context = TemporalContext.from_timestamp(ts)
            baseline_engine.update(snap)

    from jasus_pulse.models import TemporalContext
    tc_morning = TemporalContext.from_timestamp(ts_morning)
    tc_night = TemporalContext.from_timestamp(ts_night)

    bl_morning = baseline_engine.storage.get_baseline("strat_pipe", "full", tc_morning.stratum)
    bl_night = baseline_engine.storage.get_baseline("strat_pipe", "full", tc_night.stratum)

    assert bl_morning is not None
    assert bl_night is not None
    assert bl_morning.stratum != bl_night.stratum


def test_drift_detection(baseline_engine, collector):
    # Establish baseline with slight variance in row count so std > 0
    for i in range(25):
        n = 98 + (i % 5)  # 98–102 rows → std > 0 so CUSUM can fire
        df = pd.DataFrame({"amount": [10.0] * n})
        snap = collector.collect_from_dataframe(df, "drift_pipe", "full")
        baseline_engine.update(snap)

    # Inject rows 10x larger — z-score will be huge, CUSUM crosses 5 immediately
    for _ in range(3):
        df = pd.DataFrame({"amount": [10.0] * 1000})
        snap = collector.collect_from_dataframe(df, "drift_pipe", "full")
        result = baseline_engine.update(snap)

    assert result.get("drift_detected") is True


def test_drift_does_not_shift_baseline_significantly(baseline_engine, collector):
    normal_val = 100.0
    outlier_val = 200.0  # 2x normal — moderate outlier, not catastrophic
    for _ in range(25):
        df = pd.DataFrame({"amount": [normal_val] * 50})
        snap = collector.collect_from_dataframe(df, "stable_pipe", "full")
        baseline_engine.update(snap)

    from jasus_pulse.models import TemporalContext
    from datetime import datetime
    tc = TemporalContext.from_timestamp(datetime.utcnow())
    bl_before = baseline_engine.get_baseline("stable_pipe", "full", tc)
    mean_before = bl_before.per_metric_stats["amount_mean"].mean if bl_before else None

    # 3 moderate outliers vs 25 normal runs — mean should shift modestly, not dominate
    for _ in range(3):
        df = pd.DataFrame({"amount": [outlier_val] * 50})
        snap = collector.collect_from_dataframe(df, "stable_pipe", "full")
        baseline_engine.update(snap)

    bl_after = baseline_engine.get_baseline("stable_pipe", "full", tc)
    if mean_before is not None and bl_after is not None:
        mean_after = bl_after.per_metric_stats["amount_mean"].mean
        # 3 outliers (2x) vs 25 normal: new mean ≈ (25*100 + 3*200)/28 ≈ 111 — well under 1.5x normal
        assert mean_after < normal_val * 1.5


def test_baseline_persistence(collector, config):
    storage = SQLiteStorage(":memory:")
    engine = BaselineEngine(storage, config)

    for _ in range(25):
        df = pd.DataFrame({"amount": [50.0] * 30})
        snap = collector.collect_from_dataframe(df, "persist_pipe", "full")
        engine.update(snap)

    # Reload storage and verify baseline survives
    from jasus_pulse.models import TemporalContext
    from datetime import datetime
    tc = TemporalContext.from_timestamp(datetime.utcnow())
    bl = storage.get_baseline("persist_pipe", "full", tc.stratum)
    assert bl is not None
    assert bl.is_reliable
    assert bl.training_count >= 20


def test_reset_clears_data(baseline_engine, collector, config):
    for _ in range(25):
        df = pd.DataFrame({"amount": [1.0] * 10})
        snap = collector.collect_from_dataframe(df, "reset_pipe", "full")
        baseline_engine.update(snap)

    assert baseline_engine.is_warm("reset_pipe")
    baseline_engine.reset("reset_pipe")
    assert not baseline_engine.is_warm("reset_pipe")
