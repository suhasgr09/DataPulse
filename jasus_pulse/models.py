from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, computed_field, model_validator


class TemporalContext(BaseModel):
    model_config = ConfigDict(frozen=False)

    hour_of_day: int
    day_of_week: int
    is_business_hours: bool
    settlement_cycle_position: str
    stratum: str

    @classmethod
    def from_timestamp(cls, timestamp: datetime) -> "TemporalContext":
        hour = timestamp.hour
        day = timestamp.weekday()
        return cls(
            hour_of_day=hour,
            day_of_week=day,
            is_business_hours=9 <= hour < 18 and day < 5,
            settlement_cycle_position="start" if hour < 10 else "end" if hour >= 16 else "middle",
            stratum=f"{day}_{hour // 4}",
        )


class PipelineSnapshot(BaseModel):
    model_config = ConfigDict(frozen=False)

    snapshot_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    pipeline_name: str
    stage: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    temporal_context: Optional[TemporalContext] = None
    metrics: dict[str, Any] = Field(default_factory=dict)
    run_id: Optional[str] = None
    tags: dict[str, str] = Field(default_factory=dict)

    @model_validator(mode="after")
    def populate_temporal_context(self) -> "PipelineSnapshot":
        if self.temporal_context is None:
            self.temporal_context = TemporalContext.from_timestamp(self.timestamp)
        return self


class MetricStats(BaseModel):
    model_config = ConfigDict(frozen=False)

    mean: float
    std: float
    p5: float
    p95: float
    trend_slope: float
    observation_count: int
    last_updated: datetime = Field(default_factory=datetime.utcnow)


class Baseline(BaseModel):
    model_config = ConfigDict(frozen=False)

    pipeline_name: str
    stage: str
    stratum: str
    per_metric_stats: dict[str, MetricStats] = Field(default_factory=dict)
    training_count: int
    is_reliable: bool
    last_updated: datetime = Field(default_factory=datetime.utcnow)
    drift_detected: bool = False

    @computed_field
    def warmup_progress(self) -> float:
        return min(self.training_count / 20.0, 1.0)


class MetricDeviation(BaseModel):
    model_config = ConfigDict(frozen=False)

    metric_name: str
    current_value: float
    baseline_mean: float
    baseline_std: float
    deviation_pct: float
    z_score: float
    direction: Literal["above", "below", "unchanged"]


class AnomalyResult(BaseModel):
    model_config = ConfigDict(frozen=False)

    result_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    pipeline_name: str
    stage: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    composite_score: float
    severity: Literal["NORMAL", "WARNING", "CRITICAL"]
    per_metric_scores: dict[str, float] = Field(default_factory=dict)
    top_contributors: list[MetricDeviation] = Field(default_factory=list)
    is_novel: bool = False
    baseline_reliable: bool = True
    warmup_progress: Optional[float] = None
    run_id: Optional[str] = None

    @computed_field
    def is_anomaly(self) -> bool:
        return self.severity != "NORMAL"


class Explanation(BaseModel):
    model_config = ConfigDict(frozen=False)

    explanation_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    anomaly_result_id: str
    summary: str
    primary_issue: str
    suggested_action: str
    confidence: float
    source: Literal["claude", "openai", "template"]
    generated_at: datetime = Field(default_factory=datetime.utcnow)


class AlertRecord(BaseModel):
    model_config = ConfigDict(frozen=False)

    alert_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    pipeline_name: str
    severity: str
    channel: str
    sent_at: datetime = Field(default_factory=datetime.utcnow)
    acknowledged: bool = False
    acknowledged_at: Optional[datetime] = None


class JasusPulseConfig(BaseModel):
    model_config = ConfigDict(frozen=False)

    storage_backend: str
    storage_path: str
    warmup_runs: int = 20
    default_sensitivity: Literal["tight", "normal", "loose"] = "normal"
    ai_provider: Literal["claude", "openai", "template", "none"] = "claude"
    ai_model: str = "claude-sonnet-4-6"
    fallback_to_template: bool = True
    alerting_channels: list[dict] = Field(default_factory=list)
    pipeline_overrides: dict[str, dict] = Field(default_factory=dict)
