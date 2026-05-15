from __future__ import annotations

import pandas as pd

from jasus_pulse.core.collector import MetricCollector
from jasus_pulse.config import JasusPulseConfig


def test_collect_basic_metrics(sample_df):
    collector = MetricCollector(JasusPulseConfig.load())
    snapshot = collector.collect_from_dataframe(sample_df, "test", "extract")
    assert snapshot.metrics["row_count"] == 1000
    assert snapshot.metrics["column_count"] == 5


def test_collect_null_rates(sample_df):
    collector = MetricCollector(JasusPulseConfig.load())
    snapshot = collector.collect_from_dataframe(sample_df, "test", "extract")
    assert "total_null_rate" in snapshot.metrics
