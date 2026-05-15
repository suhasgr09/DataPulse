from __future__ import annotations

import logging
from typing import Any

from .base import BaseConnector

logger = logging.getLogger(__name__)


class AirflowConnector(BaseConnector):
    def on_pipeline_start(self, **kwargs: Any):
        self.client.pipeline_start(self.pipeline_name)

    def on_pipeline_end(self, output=None, stage: str = "full", **kwargs: Any):
        return self._record_output(self.pipeline_name, stage=stage, output=output, **kwargs)

    def on_stage_complete(self, stage: str, output=None, **kwargs: Any):
        return self._record_output(self.pipeline_name, stage=stage, output=output, **kwargs)

    def on_pipeline_failure(self, error: Exception, **kwargs: Any):
        self.client.record(self.pipeline_name, error_count=1, **kwargs)

    def on_success_callback(self, context: dict) -> Any:
        """Airflow on_success_callback — attach to a DAG or task."""
        task_id = context.get("task_instance", {}).task_id if hasattr(context.get("task_instance"), "task_id") else str(context.get("task_instance", "unknown"))
        dag_id = context.get("dag", {}).dag_id if hasattr(context.get("dag"), "dag_id") else str(context.get("dag", self.pipeline_name))
        duration = context.get("duration") or 0.0
        return_value = context.get("task_instance", {})
        output = getattr(return_value, "xcom_pull", None)
        metrics: dict[str, Any] = {
            "duration_seconds": float(duration),
            "task_id": task_id,
            "dag_id": dag_id,
        }
        try:
            import pandas as pd
            if isinstance(return_value, pd.DataFrame):
                return self._record_output(self.pipeline_name, stage=task_id, output=return_value, **metrics)
        except ImportError:
            pass
        return self.client.record(self.pipeline_name, stage=task_id, **metrics)

    def on_failure_callback(self, context: dict) -> Any:
        """Airflow on_failure_callback — attach to a DAG or task."""
        task_id = context.get("task_instance", {}).task_id if hasattr(context.get("task_instance"), "task_id") else str(context.get("task_instance", "unknown"))
        dag_id = context.get("dag", {}).dag_id if hasattr(context.get("dag"), "dag_id") else str(context.get("dag", self.pipeline_name))
        exception = context.get("exception")
        logger.warning("Airflow task failed: dag=%s task=%s error=%s", dag_id, task_id, exception)
        return self.client.record(
            self.pipeline_name,
            stage=task_id,
            error_count=1,
            dag_id=dag_id,
        )
