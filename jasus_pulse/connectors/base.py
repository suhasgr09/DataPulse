from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import Any

from ..config import JasusPulseConfig
from ..core.orchestrator import JasusPulseClient

logger = logging.getLogger(__name__)


def _is_spark_dataframe(obj: Any) -> bool:
    return (
        obj is not None
        and hasattr(obj, "count")
        and hasattr(obj, "columns")
        and hasattr(obj, "schema")
        and not hasattr(obj, "iloc")
    )


class BaseConnector(ABC):
    def __init__(self, pipeline_name: str, config_path: str | None = None):
        self.pipeline_name = pipeline_name
        self.config = JasusPulseConfig.load(config_path)
        self.client = JasusPulseClient(config_path=config_path, pipeline_name=pipeline_name)

    def _record_output(self, pipeline_name: str, stage: str = "full", output: Any = None, **kwargs):
        import pandas as pd
        if isinstance(output, pd.DataFrame):
            return self.client.record(pipeline_name, stage=stage, df=output, **kwargs)
        if _is_spark_dataframe(output):
            snap = self.client.collector.collect_from_spark(output, pipeline_name, stage, **kwargs)
            self.client.baseline_engine.update(snap)
            baseline = self.client.baseline_engine.get_baseline(pipeline_name, stage, snap.temporal_context)
            return self.client.anomaly_detector.score(snap, baseline)
        return self.client.record(pipeline_name, stage=stage, **kwargs)

    @abstractmethod
    def on_pipeline_start(self, **kwargs):
        raise NotImplementedError()

    @abstractmethod
    def on_pipeline_end(self, output=None, **kwargs):
        raise NotImplementedError()

    @abstractmethod
    def on_stage_complete(self, stage: str, output=None, **kwargs):
        raise NotImplementedError()

    @abstractmethod
    def on_pipeline_failure(self, error: Exception, **kwargs):
        raise NotImplementedError()
