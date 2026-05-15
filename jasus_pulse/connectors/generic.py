from __future__ import annotations

import functools
import time
from typing import Any

from .base import BaseConnector


class GenericConnector(BaseConnector):
    def monitor(self, stage: str = "full", key_columns: list[str] | None = None):
        def decorator(fn):
            @functools.wraps(fn)
            def wrapper(*args: Any, **kwargs: Any):
                self.on_pipeline_start()
                t0 = time.time()
                try:
                    result = fn(*args, **kwargs)
                    return self.on_pipeline_end(output=result, stage=stage, duration_seconds=time.time() - t0)
                except Exception as exc:
                    self.on_pipeline_failure(exc, stage=stage, duration_seconds=time.time() - t0)
                    raise
            return wrapper
        return decorator

    def on_pipeline_start(self, **kwargs: Any):
        self.client.pipeline_start(self.pipeline_name)

    def on_pipeline_end(self, output=None, stage: str = "full", **kwargs: Any):
        return self._record_output(self.pipeline_name, stage=stage, output=output, **kwargs)

    def on_stage_complete(self, stage: str, output=None, **kwargs: Any):
        return self._record_output(self.pipeline_name, stage=stage, output=output, **kwargs)

    def on_pipeline_failure(self, error: Exception, stage: str = "full", **kwargs: Any):
        self.client.record(self.pipeline_name, stage=stage, error_count=1, **kwargs)
