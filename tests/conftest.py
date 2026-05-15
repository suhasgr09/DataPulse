from __future__ import annotations

from datetime import datetime
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from jasus_pulse.config import JasusPulseConfig
from jasus_pulse.core.collector import MetricCollector
from jasus_pulse.core.baseline import BaselineEngine
from jasus_pulse.core.detector import AnomalyDetector
from jasus_pulse.storage.sqlite import SQLiteStorage


@pytest.fixture()
def config():
    return JasusPulseConfig.load()


@pytest.fixture()
def collector(config):
    return MetricCollector(config)


@pytest.fixture()
def detector(config):
    return AnomalyDetector(config)


@pytest.fixture()
def sample_df():
    df = pd.DataFrame({
        "id": range(1000),
        "amount": [None if i % 50 == 0 else float(i) for i in range(1000)],
        "category": ["payment" if i % 3 else "refund" for i in range(1000)],
        "status": ["success" if i % 30 else "failed" for i in range(1000)],
        "created_at": pd.date_range("2026-01-01", periods=1000, freq="min"),
    })
    return df


@pytest.fixture()
def storage():
    return SQLiteStorage(":memory:")


@pytest.fixture()
def baseline_engine(storage, config):
    return BaselineEngine(storage, config)


@pytest.fixture()
def warmed_baseline(baseline_engine, collector):
    """Run 25 snapshots so the baseline is warm."""
    df = pd.DataFrame({
        "amount": [float(i) for i in range(100, 200)],
        "status": ["success"] * 90 + ["failed"] * 10,
    })
    for _ in range(25):
        snapshot = collector.collect_from_dataframe(df, "test_pipeline", "full")
        baseline_engine.update(snapshot)
    return baseline_engine


@pytest.fixture()
def mock_claude_response():
    """Patch anthropic.Anthropic to return a preset JSON response."""
    fake_content = MagicMock()
    fake_content.text = (
        '{"summary": "Row count fell to 500, which is 50% below the baseline of 1000.", '
        '"primary_issue": "row_count", '
        '"suggested_action": "Check upstream source.", '
        '"confidence": 0.85}'
    )
    fake_response = MagicMock()
    fake_response.content = [fake_content]

    mock_client = MagicMock()
    mock_client.messages.create.return_value = fake_response

    with patch("jasus_pulse.ai.claude_explainer.Anthropic", return_value=mock_client):
        yield mock_client
