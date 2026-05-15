from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

from .models import JasusPulseConfig

load_dotenv()

DEFAULT_CONFIG = {
    "storage_backend": "sqlite",
    "storage_path": "./jasus-pulse.db",
    "warmup_runs": 20,
    "default_sensitivity": "normal",
    "ai_provider": "claude",
    "ai_model": "claude-sonnet-4-6",
    "fallback_to_template": True,
    "alerting_channels": [],
    "pipeline_overrides": {},
}


def _load_yaml_file(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def _find_config_path(config_path: str | None = None) -> Path | None:
    if config_path:
        return Path(config_path)

    candidate = Path("./jasus-pulse.yaml")
    if candidate.exists():
        return candidate

    home_candidate = Path.home() / ".jasus-pulse" / "config.yaml"
    if home_candidate.exists():
        return home_candidate

    package_candidate = Path(__file__).resolve().parents[1] / "config" / "jasus-pulse.yaml"
    if package_candidate.exists():
        return package_candidate

    return None


class JasusPulseConfigLoader:
    @classmethod
    def load(cls, config_path: str | None = None) -> JasusPulseConfig:
        path = _find_config_path(config_path)
        data = DEFAULT_CONFIG.copy()

        if path is not None and path.exists():
            raw = _load_yaml_file(path)
            storage = raw.get("storage", {})
            detection = raw.get("detection", {})
            ai = raw.get("ai", {})
            alerting = raw.get("alerting", {})

            data["storage_backend"] = storage.get("backend", data["storage_backend"])
            data["storage_path"] = storage.get("path", data["storage_path"])
            data["warmup_runs"] = detection.get("warmup_runs", data["warmup_runs"])
            data["default_sensitivity"] = detection.get("sensitivity", data["default_sensitivity"])
            data["ai_provider"] = ai.get("provider", data["ai_provider"])
            data["ai_model"] = ai.get("model", data["ai_model"])
            data["fallback_to_template"] = ai.get("fallback_to_template", data["fallback_to_template"])
            data["alerting_channels"] = alerting.get("channels", data["alerting_channels"])
            data["pipeline_overrides"] = raw.get("pipelines", data["pipeline_overrides"])

        data["ai_provider"] = os.getenv("JASUS_PULSE_AI_PROVIDER", data["ai_provider"])
        data["storage_path"] = os.getenv("JASUS_PULSE_DB_PATH", data["storage_path"])
        data["default_sensitivity"] = os.getenv("JASUS_PULSE_SENSITIVITY", data["default_sensitivity"])

        return JasusPulseConfig(**data)


class JasusPulseConfig(JasusPulseConfig):
    @classmethod
    def load(cls, config_path: str | None = None) -> "JasusPulseConfig":
        return JasusPulseConfigLoader.load(config_path)

    def get_pipeline_sensitivity(self, pipeline_name: str) -> str:
        override = self.pipeline_overrides.get(pipeline_name, {})
        return override.get("sensitivity", self.default_sensitivity)

    def get_pipeline_criticality(self, pipeline_name: str) -> str:
        override = self.pipeline_overrides.get(pipeline_name, {})
        return override.get("criticality", "medium")

    def get_sensitivity_thresholds(self, sensitivity_level: str) -> dict[str, float]:
        levels = {
            "tight": {"warning_threshold": 0.4, "critical_threshold": 0.65},
            "normal": {"warning_threshold": 0.5, "critical_threshold": 0.75},
            "loose": {"warning_threshold": 0.65, "critical_threshold": 0.85},
        }
        return levels.get(sensitivity_level, levels["normal"])
