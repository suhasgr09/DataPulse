# Jasus-Pulse

ETL-agnostic anomaly detection for data pipelines.

Jasus-Pulse learns the normal behavior of your pipeline runs, detects anomalies automatically, and routes AI-powered alerts through your observability channels — without requiring changes to your ETL framework.

---

## Features

- **Automatic baseline learning** — builds per-metric statistical baselines over configurable warmup runs, with temporal stratification to account for time-of-day and day-of-week patterns
- **Novelty detection** — flags genuinely new anomaly patterns distinct from previously seen issues
- **AI-powered explanations** — uses Claude or OpenAI to summarize what went wrong and suggest actions; falls back to a template engine if no API key is set
- **ETL-agnostic connectors** — first-class support for Databricks, Apache Airflow, dbt, AWS Glue, Prefect, and generic Python pipelines
- **Multi-channel alerting** — Slack, Microsoft Teams, PagerDuty, generic webhooks, and email
- **Multiple storage backends** — SQLite (default), PostgreSQL, Azure Cosmos DB
- **REST API and CLI** — inspect baselines, list anomalies, send test alerts, and reset baselines from the terminal

---

## Installation

```bash
pip install jasus-pulse
```

Optional extras for specific ETL frameworks:

```bash
pip install "jasus-pulse[databricks]"   # Databricks SDK
pip install "jasus-pulse[airflow]"      # Apache Airflow
pip install "jasus-pulse[dbt]"          # dbt-core
pip install "jasus-pulse[postgres]"     # PostgreSQL storage
pip install "jasus-pulse[all]"          # Everything
```

Requires Python 3.12+.

---

## Quickstart

### 1. Initialize

```bash
jasus-pulse init
```

This creates `jasus-pulse.yaml` and `.env.example` in your working directory.

### 2. Set your AI key (optional)

```bash
export ANTHROPIC_API_KEY=sk-ant-...
```

If omitted, Jasus-Pulse falls back to template-based explanations.

### 3. Wrap your pipeline function

```python
from jasus_pulse import JasusPulse

sg = JasusPulse(pipeline_name="my_pipeline")

@sg.monitor(stage="full")
def run_pipeline():
    # your existing pipeline logic — return a DataFrame or dict
    return df

result = run_pipeline()
print(result.severity, result.composite_score)
```

The decorator intercepts the DataFrame or dict output, extracts metrics, compares them against the learned baseline, and fires alerts when anomalies are detected. No schema changes to your data are required.

### 4. Build up a baseline

Run your pipeline at least 20 times (configurable via `warmup_runs`). After warmup, detection is active.

See [examples/quickstart.py](examples/quickstart.py) for a self-contained demo.

---

## Configuration

`jasus-pulse.yaml` controls all behavior:

```yaml
storage:
  backend: sqlite          # sqlite | postgres | cosmos
  path: ./jasus-pulse.db
  retention_days: 90

detection:
  warmup_runs: 20
  sensitivity: normal      # tight | normal | loose
  temporal_stratification: true
  novelty_detection: true

ai:
  provider: claude         # claude | openai | none
  model: claude-sonnet-4-6
  max_tokens: 500
  fallback_to_template: true

alerting:
  rate_limit:
    max_alerts_per_hour: 10
    cooldown_minutes: 30
  channels:
    - type: slack
      webhook_url: https://hooks.slack.com/...
    - type: pagerduty
      routing_key: ...
    - type: teams
      webhook_url: https://...
    - type: webhook
      url: https://your-endpoint/alerts

pipelines:
  my_pipeline:
    sensitivity: tight     # per-pipeline override
```

All values can be overridden via environment variables prefixed with `JASUS_PULSE_`.

---

## ETL Connectors

### Generic Python / decorator

```python
from jasus_pulse import JasusPulse, monitor

sg = JasusPulse(pipeline_name="my_etl")

@sg.monitor(stage="transform")
def transform(df): ...
```

### Apache Airflow

```python
from jasus_pulse.connectors.airflow import AirflowConnector

connector = AirflowConnector(pipeline_name="daily_load")
connector.on_pipeline_start()
# ... task logic ...
connector.on_pipeline_end(output=df)
```

### Databricks

```python
from jasus_pulse.connectors.databricks import DatabricksConnector

connector = DatabricksConnector(pipeline_name="delta_ingest")
connector.on_pipeline_start()
connector.on_pipeline_end(output=df)
```

### dbt

```python
from jasus_pulse.connectors.dbt import DbtConnector

connector = DbtConnector(pipeline_name="dbt_run")
connector.on_pipeline_end(output=run_result)
```

See [examples/](examples/) for full integration examples.

---

## CLI Reference

```
jasus-pulse init                          # Initialize config and database
jasus-pulse status                        # Show warmup and anomaly status for all pipelines
jasus-pulse baseline <pipeline_name>      # Print per-metric baseline statistics
jasus-pulse anomalies [--pipeline X]      # List recent anomalies
  [--last 7d] [--severity WARNING]
jasus-pulse reset-baseline <pipeline>     # Delete baseline and snapshot history
jasus-pulse test-alert                    # Fire a test alert through configured channels
jasus-pulse dashboard [--host] [--port]   # Start the REST API server (default :8080)
```

---

## REST API

Start the server:

```bash
jasus-pulse dashboard --port 8080
```

Key endpoints:

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/pipelines` | List all tracked pipelines |
| `GET` | `/pipelines/{name}/status` | Warmup and anomaly summary |
| `GET` | `/pipelines/{name}/anomalies` | Recent anomaly results |
| `GET` | `/pipelines/{name}/baseline` | Baseline statistics |
| `POST` | `/ingest` | Submit a pipeline run result programmatically |

---

## AI Explainers

| Provider | Config value | Requirement |
|----------|-------------|-------------|
| Claude (Anthropic) | `provider: claude` | `ANTHROPIC_API_KEY` |
| OpenAI | `provider: openai` | `OPENAI_API_KEY` |
| Template (no LLM) | `provider: none` | None |

Set `fallback_to_template: true` to silently degrade if the API key is missing.

---

## Storage Backends

| Backend | Config | Notes |
|---------|--------|-------|
| SQLite | `backend: sqlite` | Default, zero-setup |
| PostgreSQL | `backend: postgres` | Add `pip install "jasus-pulse[postgres]"` |
| Azure Cosmos DB | `backend: cosmos` | Requires connection string in env |

---

## Development

```bash
git clone https://github.com/suhasgr09/jasus-pulse
cd jasus-pulse
pip install -e ".[all]"
pytest tests/
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for contribution guidelines.

---

## License

MIT — see [LICENSE](LICENSE).
