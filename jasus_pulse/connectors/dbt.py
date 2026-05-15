from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from .base import BaseConnector

logger = logging.getLogger(__name__)


class DbtConnector(BaseConnector):
    def on_pipeline_start(self, **kwargs: Any):
        self.client.pipeline_start(self.pipeline_name)

    def on_pipeline_end(self, output=None, stage: str = "full", **kwargs: Any):
        return self._record_output(self.pipeline_name, stage=stage, output=output, **kwargs)

    def on_stage_complete(self, stage: str, output=None, **kwargs: Any):
        return self._record_output(self.pipeline_name, stage=stage, output=output, **kwargs)

    def on_pipeline_failure(self, error: Exception, **kwargs: Any):
        self.client.record(self.pipeline_name, error_count=1, **kwargs)

    def parse_run_results(self, results_path: str) -> list:
        path = Path(results_path)
        if not path.exists():
            logger.warning("dbt run_results.json not found at %s", results_path)
            return []

        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)

        results = []
        for node in data.get("results", []):
            unique_id = node.get("unique_id", "unknown")
            node_type = unique_id.split(".")[0] if "." in unique_id else "model"
            status = node.get("status", "unknown")
            timing = node.get("timing", [])
            duration = sum(
                t.get("completed_at", 0) - t.get("started_at", 0)
                for t in timing
                if isinstance(t.get("completed_at"), (int, float)) and isinstance(t.get("started_at"), (int, float))
            )
            adapter_response = node.get("adapter_response", {})
            row_count = adapter_response.get("rows_affected") or adapter_response.get("row_count") or 0
            metrics: dict[str, Any] = {
                "duration_seconds": float(duration),
                "error_count": 0 if status in {"success", "pass"} else 1,
                "row_count": int(row_count),
            }
            stage = node_type
            result = self.client.record(self.pipeline_name, stage=stage, **metrics)
            results.append(result)

        return results

    def monitor_project(self, project_dir: str = ".") -> list:
        results_path = Path(project_dir) / "target" / "run_results.json"
        results = self.parse_run_results(str(results_path))

        try:
            from rich.console import Console
            from rich.table import Table

            console = Console()
            table = Table(title=f"dbt anomaly scan — {self.pipeline_name}", show_lines=True)
            table.add_column("Stage")
            table.add_column("Severity")
            table.add_column("Score", justify="right")

            for r in results:
                color = "red" if r.severity == "CRITICAL" else "yellow" if r.severity == "WARNING" else "green"
                table.add_row(r.stage, f"[{color}]{r.severity}[/{color}]", f"{r.composite_score:.3f}")

            console.print(table)
        except ImportError:
            for r in results:
                logger.info("dbt stage=%s severity=%s score=%.3f", r.stage, r.severity, r.composite_score)

        return results
