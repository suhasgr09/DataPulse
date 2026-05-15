from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import Column, DateTime, Integer, MetaData, String, Text, create_engine, select, text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from .base import BaseStorage
from ..models import AlertRecord, AnomalyResult, Baseline, Explanation, MetricDeviation, MetricStats, PipelineSnapshot

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    pass


class SnapshotTable(Base):
    __tablename__ = "snapshots"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    pipeline_name: Mapped[str] = mapped_column(String(200))
    stage: Mapped[str] = mapped_column(String(100))
    stratum: Mapped[str] = mapped_column(String(50))
    timestamp: Mapped[datetime] = mapped_column(DateTime)
    metrics_json: Mapped[str] = mapped_column(Text)
    run_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    tags_json: Mapped[str] = mapped_column(Text)


class BaselineTable(Base):
    __tablename__ = "baselines"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    pipeline_name: Mapped[str] = mapped_column(String(200))
    stage: Mapped[str] = mapped_column(String(100))
    stratum: Mapped[str] = mapped_column(String(50))
    per_metric_stats_json: Mapped[str] = mapped_column(Text)
    training_count: Mapped[int] = mapped_column(Integer)
    is_reliable: Mapped[bool] = mapped_column(Integer)  # SQLite uses 0/1 for bool
    drift_detected: Mapped[bool] = mapped_column(Integer)
    updated_at: Mapped[datetime] = mapped_column(DateTime)


class AnomalyResultTable(Base):
    __tablename__ = "anomaly_results"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    result_id: Mapped[str] = mapped_column(String(100), unique=True)
    pipeline_name: Mapped[str] = mapped_column(String(200))
    stage: Mapped[str] = mapped_column(String(100))
    composite_score: Mapped[float] = mapped_column(Integer)  # Store as integer * 1000
    severity: Mapped[str] = mapped_column(String(20))
    per_metric_scores_json: Mapped[str] = mapped_column(Text)
    top_contributors_json: Mapped[str] = mapped_column(Text)
    is_novel: Mapped[bool] = mapped_column(Integer)
    baseline_reliable: Mapped[bool] = mapped_column(Integer)
    warmup_progress: Mapped[float] = mapped_column(Integer)  # Store as integer * 1000
    timestamp: Mapped[datetime] = mapped_column(DateTime)


class ExplanationTable(Base):
    __tablename__ = "explanations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    anomaly_result_id: Mapped[str] = mapped_column(String(100))
    summary: Mapped[str] = mapped_column(Text)
    primary_issue: Mapped[str] = mapped_column(Text)
    suggested_action: Mapped[str] = mapped_column(Text)
    confidence: Mapped[float] = mapped_column(Integer)  # Store as integer * 1000
    source: Mapped[str] = mapped_column(String(50))
    timestamp: Mapped[datetime] = mapped_column(DateTime)


class AlertRecordTable(Base):
    __tablename__ = "alert_records"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    alert_id: Mapped[str] = mapped_column(String(100), unique=True)
    pipeline_name: Mapped[str] = mapped_column(String(200))
    severity: Mapped[str] = mapped_column(String(20))
    channel: Mapped[str] = mapped_column(String(50))
    sent_at: Mapped[datetime] = mapped_column(DateTime)
    acknowledged: Mapped[bool] = mapped_column(Integer)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class SQLiteStorage(BaseStorage):
    def __init__(self, db_path: str = "./jasus-pulse.db"):
        self.engine = create_engine(f"sqlite:///{db_path}", future=True)
        with Session(self.engine) as session:
            session.execute(text("PRAGMA journal_mode=WAL"))
        Base.metadata.create_all(self.engine)

    def save_snapshot(self, snapshot: PipelineSnapshot) -> None:
        with Session(self.engine) as session:
            row = SnapshotTable(
                pipeline_name=snapshot.pipeline_name,
                stage=snapshot.stage,
                stratum=snapshot.temporal_context.stratum,
                timestamp=snapshot.timestamp,
                metrics_json=json.dumps(snapshot.metrics),
                run_id=snapshot.run_id,
                tags_json=json.dumps(snapshot.tags or {}),
            )
            session.add(row)
            session.commit()

    def get_snapshots(self, pipeline_name: str, stage: str, stratum: str | None = None, days_back: int = 90) -> list[PipelineSnapshot]:
        with Session(self.engine) as session:
            q = select(SnapshotTable).where(SnapshotTable.pipeline_name == pipeline_name, SnapshotTable.stage == stage)
            if stratum:
                q = q.where(SnapshotTable.stratum == stratum)
            rows = session.execute(q).scalars().all()
            return [PipelineSnapshot(
                pipeline_name=row.pipeline_name,
                stage=row.stage,
                timestamp=row.timestamp,
                temporal_context=None,
                metrics=json.loads(row.metrics_json),
                run_id=row.run_id,
                tags=json.loads(row.tags_json or "{}"),
            ) for row in rows]

    def save_baseline(self, baseline: Baseline) -> None:
        with Session(self.engine) as session:
            # Delete existing baseline for this pipeline/stage/stratum
            session.query(BaselineTable).filter_by(
                pipeline_name=baseline.pipeline_name,
                stage=baseline.stage,
                stratum=baseline.stratum
            ).delete()
            
            row = BaselineTable(
                pipeline_name=baseline.pipeline_name,
                stage=baseline.stage,
                stratum=baseline.stratum,
                per_metric_stats_json=json.dumps({
                    k: {
                        "mean": v.mean,
                        "std": v.std,
                        "p5": v.p5,
                        "p95": v.p95,
                        "trend_slope": v.trend_slope,
                        "observation_count": v.observation_count,
                    } for k, v in baseline.per_metric_stats.items()
                }),
                training_count=baseline.training_count,
                is_reliable=baseline.is_reliable,
                drift_detected=baseline.drift_detected,
                updated_at=datetime.utcnow(),
            )
            session.add(row)
            session.commit()

    def get_baseline(self, pipeline_name: str, stage: str, stratum: str) -> Baseline | None:
        with Session(self.engine) as session:
            row = session.query(BaselineTable).filter_by(
                pipeline_name=pipeline_name,
                stage=stage,
                stratum=stratum
            ).first()
            if not row:
                return None
            
            per_metric_stats = {}
            stats_dict = json.loads(row.per_metric_stats_json)
            for k, v in stats_dict.items():
                per_metric_stats[k] = MetricStats(**v)
            
            return Baseline(
                pipeline_name=row.pipeline_name,
                stage=row.stage,
                stratum=row.stratum,
                per_metric_stats=per_metric_stats,
                training_count=row.training_count,
                is_reliable=bool(row.is_reliable),
                drift_detected=bool(row.drift_detected),
            )

    def save_anomaly_result(self, result: AnomalyResult) -> None:
        with Session(self.engine) as session:
            row = AnomalyResultTable(
                result_id=result.result_id,
                pipeline_name=result.pipeline_name,
                stage=result.stage,
                composite_score=int(result.composite_score * 1000),
                severity=result.severity,
                per_metric_scores_json=json.dumps(result.per_metric_scores),
                top_contributors_json=json.dumps([
                    {
                        "metric_name": c.metric_name,
                        "current_value": c.current_value,
                        "baseline_mean": c.baseline_mean,
                        "baseline_std": c.baseline_std,
                        "deviation_pct": c.deviation_pct,
                        "z_score": c.z_score,
                        "direction": c.direction,
                    } for c in result.top_contributors
                ]),
                is_novel=result.is_novel,
                baseline_reliable=result.baseline_reliable,
                warmup_progress=int(result.warmup_progress * 1000),
                timestamp=result.timestamp,
            )
            session.add(row)
            session.commit()

    def get_recent_anomalies(self, pipeline_name: str | None = None, hours_back: int = 24) -> list[AnomalyResult]:
        with Session(self.engine) as session:
            q = select(AnomalyResultTable).where(
                AnomalyResultTable.timestamp >= datetime.utcnow() - timedelta(hours=hours_back)
            )
            if pipeline_name:
                q = q.where(AnomalyResultTable.pipeline_name == pipeline_name)
            
            rows = session.execute(q).scalars().all()
            results = []
            for row in rows:
                results.append(AnomalyResult(
                    result_id=row.result_id,
                    pipeline_name=row.pipeline_name,
                    stage=row.stage,
                    composite_score=row.composite_score / 1000.0,
                    severity=row.severity,
                    per_metric_scores=json.loads(row.per_metric_scores_json),
                    top_contributors=[
                        MetricDeviation(**c) for c in json.loads(row.top_contributors_json)
                    ],
                    is_novel=bool(row.is_novel),
                    baseline_reliable=bool(row.baseline_reliable),
                    warmup_progress=row.warmup_progress / 1000.0,
                    timestamp=row.timestamp,
                ))
            return results

    def save_explanation(self, explanation: Explanation) -> None:
        with Session(self.engine) as session:
            row = ExplanationTable(
                anomaly_result_id=explanation.anomaly_result_id,
                summary=explanation.summary,
                primary_issue=explanation.primary_issue,
                suggested_action=explanation.suggested_action,
                confidence=int(explanation.confidence * 1000),
                source=explanation.source,
                timestamp=explanation.generated_at,
            )
            session.add(row)
            session.commit()

    def get_explanation(self, anomaly_result_id: str) -> Explanation | None:
        with Session(self.engine) as session:
            row = session.query(ExplanationTable).filter_by(anomaly_result_id=anomaly_result_id).first()
            if not row:
                return None
            return Explanation(
                anomaly_result_id=row.anomaly_result_id,
                summary=row.summary,
                primary_issue=row.primary_issue,
                suggested_action=row.suggested_action,
                confidence=row.confidence / 1000.0,
                source=row.source,
                generated_at=row.timestamp,
            )

    def save_alert_record(self, alert: AlertRecord) -> None:
        with Session(self.engine) as session:
            row = AlertRecordTable(
                alert_id=alert.alert_id,
                pipeline_name=alert.pipeline_name,
                severity=alert.severity,
                channel=alert.channel,
                sent_at=alert.sent_at,
                acknowledged=alert.acknowledged,
                acknowledged_at=alert.acknowledged_at,
            )
            session.add(row)
            session.commit()

    def get_pipeline_names(self) -> list[str]:
        with Session(self.engine) as session:
            rows = session.query(SnapshotTable.pipeline_name).distinct().all()
            return [row[0] for row in rows]

    def get_pipeline_stats(self, pipeline_name: str) -> dict[str, Any]:
        with Session(self.engine) as session:
            total_runs = session.query(SnapshotTable).filter_by(pipeline_name=pipeline_name).count()
            last_run = session.query(SnapshotTable).filter_by(pipeline_name=pipeline_name).order_by(SnapshotTable.timestamp.desc()).first()
            return {
                "total_runs": total_runs,
                "last_run_timestamp": last_run.timestamp if last_run else None,
            }

    def delete_pipeline_data(self, pipeline_name: str, stage: str | None = None) -> None:
        with Session(self.engine) as session:
            # Delete snapshots
            q = session.query(SnapshotTable).filter_by(pipeline_name=pipeline_name)
            if stage:
                q = q.filter_by(stage=stage)
            q.delete()
            
            # Delete baselines
            q = session.query(BaselineTable).filter_by(pipeline_name=pipeline_name)
            if stage:
                q = q.filter_by(stage=stage)
            q.delete()
            
            # Delete anomaly results
            q = session.query(AnomalyResultTable).filter_by(pipeline_name=pipeline_name)
            if stage:
                q = q.filter_by(stage=stage)
            q.delete()
            
            session.commit()

    def cleanup_old_data(self, retention_days: int = 90) -> None:
        cutoff = datetime.utcnow() - timedelta(days=retention_days)
        with Session(self.engine) as session:
            session.query(SnapshotTable).filter(SnapshotTable.timestamp < cutoff).delete()
            session.query(AnomalyResultTable).filter(AnomalyResultTable.timestamp < cutoff).delete()
            session.query(ExplanationTable).filter(ExplanationTable.timestamp < cutoff).delete()
            session.query(AlertRecordTable).filter(AlertRecordTable.timestamp < cutoff).delete()
            session.commit()
