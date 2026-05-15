from __future__ import annotations

from .base import BaseStorage


class CosmosStorage(BaseStorage):
    def __init__(self, connection_string: str):
        self.connection_string = connection_string

    def save_snapshot(self, snapshot):
        pass

    def get_snapshots(self, pipeline_name, stage, stratum=None, days_back=90):
        return []

    def save_baseline(self, baseline):
        pass

    def get_baseline(self, pipeline_name, stage, stratum):
        return None

    def save_anomaly_result(self, result):
        pass

    def get_recent_anomalies(self, pipeline_name=None, hours_back=24):
        return []

    def save_explanation(self, explanation):
        pass

    def get_explanation(self, anomaly_result_id):
        return None

    def save_alert_record(self, alert):
        pass

    def get_pipeline_names(self):
        return []

    def get_pipeline_stats(self, pipeline_name):
        return {}

    def delete_pipeline_data(self, pipeline_name, stage=None):
        pass

    def cleanup_old_data(self, retention_days=90):
        pass
