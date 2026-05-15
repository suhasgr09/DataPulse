from __future__ import annotations

import hashlib
import logging
import time
from datetime import datetime
from typing import Any

import numpy as np
import pandas as pd

from ..models import PipelineSnapshot, TemporalContext
from ..config import JasusPulseConfig

logger = logging.getLogger(__name__)


class MetricCollector:
    def __init__(self, config: JasusPulseConfig):
        self.config = config

    def collect(self, pipeline_name: str, stage: str, **metrics: Any) -> PipelineSnapshot:
        start = time.time()
        timestamp = datetime.utcnow()
        try:
            snapshot = PipelineSnapshot(
                pipeline_name=pipeline_name,
                stage=stage,
                timestamp=timestamp,
                temporal_context=TemporalContext.from_timestamp(timestamp),
                metrics={**metrics},
            )
            snapshot.metrics["collection_duration_ms"] = (time.time() - start) * 1000.0
            return snapshot
        except Exception as exc:
            logger.warning("Collector failed: %s", exc)
            return PipelineSnapshot(
                pipeline_name=pipeline_name,
                stage=stage,
                timestamp=timestamp,
                temporal_context=TemporalContext.from_timestamp(timestamp),
                metrics={"collection_duration_ms": (time.time() - start) * 1000.0},
            )

    def collect_from_dataframe(self, df: pd.DataFrame, pipeline_name: str, stage: str, key_columns: list[str] | None = None, **extra_metrics: Any) -> PipelineSnapshot:
        start = time.time()
        timestamp = datetime.utcnow()
        metrics: dict[str, Any] = {}
        try:
            if df is None or not hasattr(df, "columns"):
                raise ValueError("DataFrame is required")

            metrics["row_count"] = len(df)
            metrics["column_count"] = len(df.columns)
            metrics["schema_hash"] = self._compute_schema_hash(df)
            metrics["null_rate"] = df.isnull().mean().to_dict()
            metrics["total_null_rate"] = float(df.isnull().mean().mean())

            for col in df.columns:
                if pd.api.types.is_numeric_dtype(df[col]):
                    values = df[col].dropna()
                    metrics[f"{col}_mean"] = float(values.mean()) if len(values) else 0.0
                    metrics[f"{col}_std"] = float(values.std(ddof=0)) if len(values) else 0.0
                    metrics[f"{col}_min"] = float(values.min()) if len(values) else 0.0
                    metrics[f"{col}_max"] = float(values.max()) if len(values) else 0.0
                    metrics[f"{col}_p5"] = float(values.quantile(0.05)) if len(values) else 0.0
                    metrics[f"{col}_p95"] = float(values.quantile(0.95)) if len(values) else 0.0
                elif df[col].dtype.name == "category" or df[col].dtype == object:
                    non_empty = len(df)
                    metrics[f"{col}_cardinality"] = int(df[col].nunique())
                    if non_empty:
                        counts = df[col].value_counts()
                        top_rate = float(counts.iloc[0] / non_empty)
                    else:
                        top_rate = 0.0
                    metrics[f"{col}_top_value_rate"] = top_rate

            if key_columns:
                for key in key_columns:
                    if key in df.columns:
                        metrics[f"{key}_null_rate"] = float(df[key].isnull().mean())

        except Exception as exc:
            logger.warning("collect_from_dataframe failed: %s", exc)
        finally:
            metrics.update(extra_metrics)
            metrics["collection_duration_ms"] = (time.time() - start) * 1000.0
            return PipelineSnapshot(
                pipeline_name=pipeline_name,
                stage=stage,
                timestamp=timestamp,
                temporal_context=TemporalContext.from_timestamp(timestamp),
                metrics=metrics,
            )

    def collect_from_spark(self, df: Any, pipeline_name: str, stage: str, **extra_metrics: Any) -> PipelineSnapshot:
        start = time.time()
        timestamp = datetime.utcnow()
        metrics: dict[str, Any] = {}
        try:
            from pyspark.sql import functions as F

            metrics["row_count"] = int(df.count())
            metrics["column_count"] = len(df.columns)
            numeric_cols = [f.name for f in df.schema if str(f.dataType).lower() in {"double", "float", "integer", "long", "decimal"}]
            string_cols = [f.name for f in df.schema if str(f.dataType).lower() in {"string", "varchar"}]

            agg_exprs = []
            for c in numeric_cols:
                agg_exprs += [
                    F.mean(c).alias(f"{c}__mean"),
                    F.stddev(c).alias(f"{c}__std"),
                    F.min(c).alias(f"{c}__min"),
                    F.max(c).alias(f"{c}__max"),
                ]
            if agg_exprs:
                row = df.select(*agg_exprs).collect()[0]
                for col in numeric_cols:
                    metrics[f"{col}_mean"] = float(row[f"{col}__mean"] or 0.0)
                    metrics[f"{col}_std"] = float(row[f"{col}__std"] or 0.0)
                    metrics[f"{col}_min"] = float(row[f"{col}__min"] or 0.0)
                    metrics[f"{col}_max"] = float(row[f"{col}__max"] or 0.0)

            if string_cols:
                counts = df.select(*[F.countDistinct(c).alias(c) for c in string_cols]).collect()[0]
                for col in string_cols:
                    metrics[f"{col}_cardinality"] = int(counts[col]) if counts[col] is not None else 0
        except ImportError:
            logger.warning("PySpark is not installed. Spark collection not available.")
        except Exception as exc:
            logger.warning("collect_from_spark failed: %s", exc)
        finally:
            metrics.update(extra_metrics)
            metrics["collection_duration_ms"] = (time.time() - start) * 1000.0
            return PipelineSnapshot(
                pipeline_name=pipeline_name,
                stage=stage,
                timestamp=timestamp,
                temporal_context=TemporalContext.from_timestamp(timestamp),
                metrics=metrics,
            )

    def _compute_schema_hash(self, df: pd.DataFrame) -> str:
        values = [f"{col}:{df[col].dtype}" for col in sorted(df.columns)]
        digest = hashlib.sha256("|".join(values).encode("utf-8")).hexdigest()
        return digest
