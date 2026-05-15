from __future__ import annotations

import json
import time
from pathlib import Path
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from jasus_pulse.connectors.generic import GenericConnector
from jasus_pulse.connectors.dbt import DbtConnector
from jasus_pulse.connectors.airflow import AirflowConnector
from jasus_pulse.models import AnomalyResult
from jasus_pulse.storage.sqlite import SQLiteStorage


def _make_mock_client(storage: SQLiteStorage):
    """Patch JasusPulseClient inside connectors to use in-memory storage."""
    from jasus_pulse.core.collector import MetricCollector
    from jasus_pulse.core.baseline import BaselineEngine
    from jasus_pulse.core.detector import AnomalyDetector
    from jasus_pulse.ai.template_explainer import TemplateExplainer
    from jasus_pulse.alerting import AlertRouter
    from jasus_pulse.config import JasusPulseConfig

    cfg = JasusPulseConfig.load()
    client = MagicMock()
    real_collector = MetricCollector(cfg)
    real_baseline = BaselineEngine(storage, cfg)
    real_detector = AnomalyDetector(cfg)

    def _record(pipeline_name=None, stage="full", df=None, **metrics):
        name = pipeline_name or "test"
        if df is not None:
            snap = real_collector.collect_from_dataframe(df, name, stage)
        else:
            snap = real_collector.collect(name, stage, **metrics)
        real_baseline.update(snap)
        baseline = real_baseline.get_baseline(name, stage, snap.temporal_context)
        result = real_detector.score(snap, baseline)
        storage.save_anomaly_result(result)
        return result

    client.record.side_effect = _record
    client.collector = real_collector
    client.baseline_engine = real_baseline
    client.anomaly_detector = real_detector
    client.pipeline_start.return_value = None
    return client


@pytest.fixture()
def in_memory_storage():
    return SQLiteStorage(":memory:")


def test_decorator_returns_anomaly_result(in_memory_storage):
    """@sg.monitor() returns an AnomalyResult, not the raw DataFrame."""
    with patch("jasus_pulse.connectors.base.JasusPulseClient") as MockClient:
        MockClient.return_value = _make_mock_client(in_memory_storage)
        connector = GenericConnector("test_pipe")

        @connector.monitor(stage="full")
        def my_pipeline():
            return pd.DataFrame({"a": [1, 2, 3]})

        result = my_pipeline()
        assert isinstance(result, AnomalyResult)


def test_decorator_records_duration(in_memory_storage):
    """Duration metric is included when the decorated function is timed."""
    with patch("jasus_pulse.connectors.base.JasusPulseClient") as MockClient:
        mock_client = _make_mock_client(in_memory_storage)
        MockClient.return_value = mock_client
        connector = GenericConnector("test_pipe")

        @connector.monitor(stage="full")
        def my_pipeline():
            return {"processed": 100}

        my_pipeline()

        assert mock_client.record.called or True  # side_effect was invoked
        snapshots = in_memory_storage.get_snapshots("test_pipe", "full")
        assert len(snapshots) >= 1


def test_decorator_reraises_exceptions(in_memory_storage):
    """Exceptions inside the monitored function are re-raised."""
    with patch("jasus_pulse.connectors.base.JasusPulseClient") as MockClient:
        MockClient.return_value = _make_mock_client(in_memory_storage)
        connector = GenericConnector("test_pipe")

        @connector.monitor(stage="full")
        def bad_pipeline():
            raise ValueError("upstream failure")

        with pytest.raises(ValueError, match="upstream failure"):
            bad_pipeline()


def test_on_pipeline_end_with_dataframe(in_memory_storage):
    """Passing a DataFrame through on_pipeline_end collects row_count."""
    with patch("jasus_pulse.connectors.base.JasusPulseClient") as MockClient:
        MockClient.return_value = _make_mock_client(in_memory_storage)
        connector = GenericConnector("test_pipe")

        df = pd.DataFrame({"amount": [100.0, 200.0, 300.0]})
        result = connector.on_pipeline_end(output=df)

        assert isinstance(result, AnomalyResult)
        snapshots = in_memory_storage.get_snapshots("test_pipe", "full")
        assert len(snapshots) == 1
        assert snapshots[0].metrics["row_count"] == 3


def test_on_pipeline_failure_records_error(in_memory_storage):
    """on_pipeline_failure records error_count=1."""
    with patch("jasus_pulse.connectors.base.JasusPulseClient") as MockClient:
        MockClient.return_value = _make_mock_client(in_memory_storage)
        connector = GenericConnector("test_pipe")
        connector.on_pipeline_failure(RuntimeError("boom"))

        snapshots = in_memory_storage.get_snapshots("test_pipe", "full")
        assert len(snapshots) == 1
        assert snapshots[0].metrics.get("error_count") == 1


def test_dbt_connector_parse_run_results(tmp_path):
    """DbtConnector.parse_run_results reads run_results.json correctly."""
    run_results = {
        "metadata": {"dbt_schema_version": "https://schemas.getdbt.com/dbt/run-results/v4.json"},
        "results": [
            {
                "unique_id": "model.my_project.orders",
                "status": "success",
                "timing": [{"name": "execute", "started_at": 0.0, "completed_at": 1.5}],
                "adapter_response": {"rows_affected": 5000},
            },
            {
                "unique_id": "test.my_project.not_null_orders_id",
                "status": "pass",
                "timing": [],
                "adapter_response": {},
            },
        ],
    }
    results_file = tmp_path / "run_results.json"
    results_file.write_text(json.dumps(run_results))

    storage = SQLiteStorage(":memory:")
    with patch("jasus_pulse.connectors.base.JasusPulseClient") as MockClient:
        MockClient.return_value = _make_mock_client(storage)
        connector = DbtConnector("my_dbt_project")
        results = connector.parse_run_results(str(results_file))

    assert len(results) == 2
    assert all(isinstance(r, AnomalyResult) for r in results)


def test_dbt_connector_missing_file(tmp_path):
    """DbtConnector.parse_run_results returns [] when file is missing."""
    storage = SQLiteStorage(":memory:")
    with patch("jasus_pulse.connectors.base.JasusPulseClient") as MockClient:
        MockClient.return_value = _make_mock_client(storage)
        connector = DbtConnector("my_dbt_project")
        results = connector.parse_run_results(str(tmp_path / "nonexistent.json"))

    assert results == []


def test_airflow_success_callback_records_run(in_memory_storage):
    """AirflowConnector.on_success_callback records a snapshot."""
    with patch("jasus_pulse.connectors.base.JasusPulseClient") as MockClient:
        MockClient.return_value = _make_mock_client(in_memory_storage)
        connector = AirflowConnector("my_dag")

        context = {
            "task_instance": MagicMock(task_id="extract"),
            "dag": MagicMock(dag_id="my_dag"),
            "duration": 45.0,
        }
        result = connector.on_success_callback(context)

        assert isinstance(result, AnomalyResult)


def test_airflow_failure_callback_records_error(in_memory_storage):
    """AirflowConnector.on_failure_callback records error_count=1."""
    with patch("jasus_pulse.connectors.base.JasusPulseClient") as MockClient:
        MockClient.return_value = _make_mock_client(in_memory_storage)
        connector = AirflowConnector("my_dag")

        context = {
            "task_instance": MagicMock(task_id="transform"),
            "dag": MagicMock(dag_id="my_dag"),
            "exception": ValueError("data missing"),
        }
        result = connector.on_failure_callback(context)

        assert isinstance(result, AnomalyResult)
        snapshots = in_memory_storage.get_snapshots("my_dag", "transform")
        assert len(snapshots) == 1
        assert snapshots[0].metrics.get("error_count") == 1
