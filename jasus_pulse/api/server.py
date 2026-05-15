from __future__ import annotations

import time
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse

from .routes import router

app = FastAPI(title="Jasus-Pulse", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_request_timing(request: Request, call_next):
    t0 = time.perf_counter()
    response: Response = await call_next(request)
    elapsed_ms = (time.perf_counter() - t0) * 1000
    response.headers["X-Response-Time-Ms"] = f"{elapsed_ms:.1f}"
    return response


app.include_router(router)


_DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Jasus-Pulse Dashboard</title>
<style>
  body { font-family: system-ui, sans-serif; background: #0f172a; color: #e2e8f0; margin: 0; padding: 24px; }
  h1 { color: #38bdf8; }
  .cards { display: flex; gap: 16px; flex-wrap: wrap; margin: 24px 0; }
  .card { background: #1e293b; border-radius: 8px; padding: 16px 24px; min-width: 160px; }
  .card .label { font-size: 0.8rem; color: #94a3b8; text-transform: uppercase; }
  .card .value { font-size: 2rem; font-weight: 700; }
  .critical { color: #f87171; }
  .warning { color: #fbbf24; }
  .normal { color: #4ade80; }
  table { width: 100%; border-collapse: collapse; background: #1e293b; border-radius: 8px; overflow: hidden; }
  th { background: #334155; padding: 10px 16px; text-align: left; font-size: 0.85rem; color: #94a3b8; }
  td { padding: 10px 16px; border-top: 1px solid #334155; }
  tr:hover td { background: #273449; }
</style>
</head>
<body>
<h1>Jasus-Pulse Dashboard</h1>
<div id="cards" class="cards"><p style="color:#94a3b8">Loading…</p></div>
<h2 style="color:#94a3b8;font-size:1rem;text-transform:uppercase;letter-spacing:.05em">Pipelines</h2>
<table id="pipeline-table">
  <thead><tr><th>Pipeline</th><th>Total Runs</th><th>Last Run</th><th>Anomalies (24h)</th></tr></thead>
  <tbody id="pipeline-body"><tr><td colspan="4" style="color:#64748b">Loading…</td></tr></tbody>
</table>
<script>
async function load() {
  const data = await fetch('/api/dashboard').then(r => r.json());
  document.getElementById('cards').innerHTML = `
    <div class="card"><div class="label">Pipelines</div><div class="value">${data.pipelines.length}</div></div>
    <div class="card"><div class="label">Anomalies 24h</div><div class="value">${data.total_anomalies_24h}</div></div>
    <div class="card"><div class="label critical">Critical</div><div class="value critical">${data.critical_count}</div></div>
    <div class="card"><div class="label warning">Warning</div><div class="value warning">${data.warning_count}</div></div>
  `;
  const tbody = document.getElementById('pipeline-body');
  tbody.innerHTML = data.pipelines.length ? data.pipelines.map(p => `
    <tr>
      <td>${p.pipeline_name}</td>
      <td>${p.total_runs}</td>
      <td>${p.last_run_timestamp ? p.last_run_timestamp.replace('T',' ').slice(0,16) : '-'}</td>
      <td>${p.recent_anomaly_count ? '<span class="warning">'+p.recent_anomaly_count+'</span>' : '0'}</td>
    </tr>
  `).join('') : '<tr><td colspan="4" style="color:#64748b">No pipelines tracked yet.</td></tr>';
}
load();
setInterval(load, 30000);
</script>
</body>
</html>"""


@app.get("/", response_class=HTMLResponse)
def dashboard_ui():
    return HTMLResponse(content=_DASHBOARD_HTML)
