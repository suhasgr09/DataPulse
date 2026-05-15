from __future__ import annotations

import logging
from typing import Any

from .base import BaseConnector, _is_spark_dataframe

logger = logging.getLogger(__name__)


class DatabricksConnector(BaseConnector):
    def on_pipeline_start(self, **kwargs: Any):
        run_id = self._get_databricks_run_id()
        self.client.pipeline_start(self.pipeline_name)
        if run_id:
            logger.info("Databricks job_run_id: %s", run_id)

    def on_pipeline_end(self, output=None, stage: str = "full", **kwargs: Any):
        run_id = self._get_databricks_run_id()
        if run_id:
            kwargs.setdefault("run_id", run_id)
        return self._record_output(self.pipeline_name, stage=stage, output=output, **kwargs)

    def on_stage_complete(self, stage: str, output=None, **kwargs: Any):
        return self._record_output(self.pipeline_name, stage=stage, output=output, **kwargs)

    def on_pipeline_failure(self, error: Exception, **kwargs: Any):
        self.client.record(self.pipeline_name, error_count=1, **kwargs)

    def _get_databricks_run_id(self) -> str | None:
        try:
            from dbutils import DBUtils  # type: ignore[import]
            tags = DBUtils(spark).notebook.entry_point.getDbutils().notebook().getContext().tags().toString()  # type: ignore[name-defined]
            return tags
        except Exception:
            pass
        try:
            import os
            return os.environ.get("DATABRICKS_JOB_RUN_ID")
        except Exception:
            return None
