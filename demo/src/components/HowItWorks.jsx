const steps = [
  {
    num: '01',
    title: 'Wrap your pipeline',
    desc: 'Add the @monitor decorator (or a connector for Airflow/dbt/Databricks). Zero changes to your pipeline logic.',
    code: `from jasus_pulse import JasusPulse

sg = JasusPulse(pipeline_name="daily_ingest")

@sg.monitor(stage="transform")
def transform(df):
    return df  # unchanged`,
  },
  {
    num: '02',
    title: 'Warm up the baseline',
    desc: 'Jasus-Pulse silently observes the first N runs (default 20) and builds a per-metric statistical model — no configuration needed.',
    code: `# Run your pipeline normally — detection starts after warmup
$ jasus-pulse status

daily_ingest   warmup 14/20   LEARNING`,
  },
  {
    num: '03',
    title: 'Anomalies are detected automatically',
    desc: 'After warmup, every run is scored against the baseline. Deviations above the sensitivity threshold generate an anomaly record.',
    code: `AnomalyResult(
  severity="WARNING",
  composite_score=0.87,
  anomalous_metrics=["row_count", "null_rate"],
  is_novel=True,
)`,
  },
  {
    num: '04',
    title: 'AI explains what went wrong',
    desc: 'Claude or OpenAI summarizes the anomaly and suggests next steps. The explanation is stored alongside the anomaly record.',
    code: `"Row count dropped 42% vs baseline (μ=1.2M, got
697K). Null rate in 'amount' column spiked to 18%
(baseline < 0.3%). Likely cause: upstream source
export truncated at midnight. Check raw file size."`,
  },
  {
    num: '05',
    title: 'Alerts routed to your channels',
    desc: 'Formatted alerts go to Slack, PagerDuty, Teams, or webhooks — with built-in rate limiting so on-call isn\'t spammed.',
    code: `alerting:
  rate_limit:
    max_alerts_per_hour: 10
    cooldown_minutes: 30
  channels:
    - type: slack
      webhook_url: https://hooks.slack.com/...
    - type: pagerduty
      routing_key: ...`,
  },
]

export default function HowItWorks() {
  return (
    <section id="how-it-works" style={{ padding: '80px 0', background: 'var(--bg2)', borderTop: '1px solid var(--border)', borderBottom: '1px solid var(--border)' }}>
      <div className="container">
        <div style={{ textAlign: 'center', marginBottom: 64 }}>
          <div className="section-label">How it works</div>
          <h2>From zero to anomaly detection in five minutes</h2>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: 48 }}>
          {steps.map((s, i) => (
            <div key={s.num} style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))',
              gap: 40,
              alignItems: 'center',
            }}>
              {i % 2 !== 0 && (
                <CodeBlock code={s.code} />
              )}
              <div>
                <div style={{ fontSize: '3rem', fontWeight: 900, color: 'var(--border-light)', lineHeight: 1, marginBottom: 12 }}>{s.num}</div>
                <h3 style={{ fontSize: '1.3rem', marginBottom: 10 }}>{s.title}</h3>
                <p style={{ color: 'var(--text-dim)', lineHeight: 1.7 }}>{s.desc}</p>
              </div>
              {i % 2 === 0 && (
                <CodeBlock code={s.code} />
              )}
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}

function CodeBlock({ code }) {
  return (
    <div style={{
      background: 'var(--bg)', border: '1px solid var(--border)',
      borderRadius: 10, overflow: 'hidden',
    }}>
      <div style={{
        display: 'flex', gap: 6, padding: '10px 16px',
        borderBottom: '1px solid var(--border)', background: 'var(--bg3)',
      }}>
        {['#ef4444','#eab308','#22c55e'].map(c => (
          <div key={c} style={{ width: 10, height: 10, borderRadius: '50%', background: c }} />
        ))}
      </div>
      <pre style={{ padding: '20px', overflowX: 'auto', lineHeight: 1.65, color: 'var(--text-dim)', fontSize: '0.82rem' }}>
        <code>{code}</code>
      </pre>
    </div>
  )
}
