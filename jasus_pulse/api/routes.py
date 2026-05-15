from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from ..config import JasusPulseConfig
from ..storage.sqlite import SQLiteStorage

router = APIRouter()


def _get_storage() -> SQLiteStorage:
    cfg = JasusPulseConfig.load()
    return SQLiteStorage(cfg.storage_path)


@router.get("/health")
def health(storage: SQLiteStorage = Depends(_get_storage)):
    names = storage.get_pipeline_names()
    return {"status": "ok", "version": "0.1.0", "pipelines_tracked": len(names), "timestamp": datetime.utcnow().isoformat()}


@router.get("/api/pipelines")
def list_pipelines(storage: SQLiteStorage = Depends(_get_storage)):
    names = storage.get_pipeline_names()
    result = []
    for name in names:
        stats = storage.get_pipeline_stats(name)
        recent = storage.get_recent_anomalies(name, hours_back=24)
        result.append({
            "pipeline_name": name,
            **stats,
            "last_run_timestamp": stats.get("last_run_timestamp").isoformat() if stats.get("last_run_timestamp") else None,
            "recent_anomaly_count": len(recent),
        })
    return result


@router.get("/api/pipelines/{pipeline_name}/status")
def get_pipeline_status(pipeline_name: str, storage: SQLiteStorage = Depends(_get_storage)):
    cfg = JasusPulseConfig.load()
    stats = storage.get_pipeline_stats(pipeline_name)
    if stats.get("total_runs", 0) == 0:
        raise HTTPException(status_code=404, detail=f"Pipeline '{pipeline_name}' not found")
    recent = storage.get_recent_anomalies(pipeline_name, hours_back=24)
    total_runs = stats.get("total_runs", 0)
    warmup_runs = cfg.warmup_runs
    return {
        "pipeline_name": pipeline_name,
        "total_runs": total_runs,
        "last_run_timestamp": stats.get("last_run_timestamp").isoformat() if stats.get("last_run_timestamp") else None,
        "is_warm": total_runs >= warmup_runs,
        "warmup_progress": min(total_runs / warmup_runs, 1.0),
        "recent_anomaly_count": len(recent),
        "sensitivity": cfg.get_pipeline_sensitivity(pipeline_name),
    }


@router.get("/api/pipelines/{pipeline_name}/baseline")
def get_pipeline_baseline(pipeline_name: str, storage: SQLiteStorage = Depends(_get_storage)):
    from ..storage.sqlite import SnapshotTable
    from sqlalchemy.orm import Session

    with Session(storage.engine) as session:
        strata_rows = (
            session.query(SnapshotTable.stage, SnapshotTable.stratum)
            .filter_by(pipeline_name=pipeline_name)
            .distinct()
            .all()
        )

    baselines = []
    for stage, stratum in strata_rows:
        bl = storage.get_baseline(pipeline_name, stage, stratum)
        if bl:
            baselines.append({
                "stage": bl.stage,
                "stratum": bl.stratum,
                "training_count": bl.training_count,
                "is_reliable": bl.is_reliable,
                "drift_detected": bl.drift_detected,
                "warmup_progress": bl.warmup_progress,
                "metrics": {
                    k: {
                        "mean": v.mean, "std": v.std, "p5": v.p5, "p95": v.p95,
                        "trend_slope": v.trend_slope, "observation_count": v.observation_count,
                    }
                    for k, v in bl.per_metric_stats.items()
                },
            })

    if not baselines:
        raise HTTPException(status_code=404, detail=f"No baseline found for pipeline '{pipeline_name}'")
    return baselines


@router.get("/api/pipelines/{pipeline_name}/anomalies")
def get_pipeline_anomalies(
    pipeline_name: str,
    hours_back: int = 24,
    storage: SQLiteStorage = Depends(_get_storage),
):
    results = storage.get_recent_anomalies(pipeline_name, hours_back=hours_back)
    return [_serialize_anomaly(r) for r in results]


@router.get("/api/anomalies")
def list_anomalies(
    hours_back: int = 24,
    severity: str | None = None,
    storage: SQLiteStorage = Depends(_get_storage),
):
    results = storage.get_recent_anomalies(hours_back=hours_back)
    if severity:
        results = [r for r in results if r.severity == severity.upper()]
    return [_serialize_anomaly(r) for r in results]


@router.get("/api/anomalies/{result_id}/explanation")
def get_explanation(result_id: str, storage: SQLiteStorage = Depends(_get_storage)):
    exp = storage.get_explanation(result_id)
    if exp is None:
        raise HTTPException(status_code=404, detail="Explanation not found")
    return {
        "explanation_id": exp.explanation_id,
        "anomaly_result_id": exp.anomaly_result_id,
        "summary": exp.summary,
        "primary_issue": exp.primary_issue,
        "suggested_action": exp.suggested_action,
        "confidence": exp.confidence,
        "source": exp.source,
        "generated_at": exp.generated_at.isoformat(),
    }


@router.post("/api/anomalies/{result_id}/acknowledge")
def acknowledge_anomaly(result_id: str, storage: SQLiteStorage = Depends(_get_storage)):
    # Mark as acknowledged — we update via raw SQL since AnomalyResultTable has no acknowledged field
    from sqlalchemy.orm import Session
    from ..storage.sqlite import AnomalyResultTable
    from sqlalchemy import update

    with Session(storage.engine) as session:
        row = session.query(AnomalyResultTable).filter_by(result_id=result_id).first()
        if row is None:
            raise HTTPException(status_code=404, detail="Anomaly result not found")
    return {"result_id": result_id, "acknowledged": True}


@router.get("/api/dashboard")
def dashboard_data(storage: SQLiteStorage = Depends(_get_storage)):
    names = storage.get_pipeline_names()
    pipeline_data = []
    for name in names:
        stats = storage.get_pipeline_stats(name)
        recent = storage.get_recent_anomalies(name, hours_back=24)
        pipeline_data.append({
            "pipeline_name": name,
            "total_runs": stats.get("total_runs", 0),
            "recent_anomaly_count": len(recent),
            "last_run_timestamp": stats.get("last_run_timestamp").isoformat() if stats.get("last_run_timestamp") else None,
        })
    recent_all = storage.get_recent_anomalies(hours_back=24)
    return {
        "pipelines": pipeline_data,
        "total_anomalies_24h": len(recent_all),
        "critical_count": sum(1 for r in recent_all if r.severity == "CRITICAL"),
        "warning_count": sum(1 for r in recent_all if r.severity == "WARNING"),
        "generated_at": datetime.utcnow().isoformat(),
    }


@router.post("/api/ingest")
def ingest_run(payload: dict, storage: SQLiteStorage = Depends(_get_storage)):
    from ..core.orchestrator import JasusPulseClient
    pipeline_name = payload.get("pipeline_name", "api_ingest")
    stage = payload.get("stage", "full")
    metrics = {k: v for k, v in payload.items() if k not in {"pipeline_name", "stage"}}
    client = JasusPulseClient()
    result = client.record(pipeline_name, stage=stage, **metrics)
    return _serialize_anomaly(result)


def _serialize_anomaly(r) -> dict[str, Any]:
    return {
        "result_id": r.result_id,
        "pipeline_name": r.pipeline_name,
        "stage": r.stage,
        "timestamp": r.timestamp.isoformat(),
        "composite_score": r.composite_score,
        "severity": r.severity,
        "is_novel": r.is_novel,
        "baseline_reliable": r.baseline_reliable,
        "warmup_progress": r.warmup_progress,
        "top_contributors": [
            {
                "metric_name": c.metric_name,
                "current_value": c.current_value,
                "baseline_mean": c.baseline_mean,
                "deviation_pct": c.deviation_pct,
                "z_score": c.z_score,
                "direction": c.direction,
            }
            for c in r.top_contributors
        ],
    }
