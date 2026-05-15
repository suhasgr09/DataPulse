import { Brain, TrendingUp, Layers, Bell, Database, Terminal } from 'lucide-react'

const features = [
  {
    icon: <TrendingUp size={22} />,
    title: 'Automatic baseline learning',
    desc: 'Builds per-metric statistical baselines over configurable warmup runs, with temporal stratification for time-of-day and day-of-week patterns.',
  },
  {
    icon: <Brain size={22} />,
    title: 'AI-powered explanations',
    desc: 'Uses Claude or OpenAI to summarize what went wrong and suggest remediation steps. Falls back to a template engine if no API key is set.',
  },
  {
    icon: <Layers size={22} />,
    title: 'ETL-agnostic connectors',
    desc: 'First-class support for Databricks, Apache Airflow, dbt, AWS Glue, Prefect, and generic Python pipelines — wrap with one decorator.',
  },
  {
    icon: <Bell size={22} />,
    title: 'Multi-channel alerting',
    desc: 'Route alerts to Slack, Microsoft Teams, PagerDuty, generic webhooks, and email with built-in rate limiting and cooldown.',
  },
  {
    icon: <Database size={22} />,
    title: 'Pluggable storage',
    desc: 'SQLite out of the box, PostgreSQL for teams, Azure Cosmos DB for cloud-native deployments. All backed by SQLAlchemy 2.0.',
  },
  {
    icon: <Terminal size={22} />,
    title: 'REST API & CLI',
    desc: 'Inspect baselines, list anomalies, send test alerts, and reset baselines from the terminal or via HTTP — no dashboard login required.',
  },
]

export default function Features() {
  return (
    <section id="features" style={{ padding: '80px 0' }}>
      <div className="container">
        <div style={{ textAlign: 'center', marginBottom: 56 }}>
          <div className="section-label">Features</div>
          <h2>Everything you need, nothing you don't</h2>
          <p style={{ color: 'var(--text-dim)', marginTop: 12, fontSize: '1rem' }}>
            Drop-in monitoring for any Python data pipeline in under five minutes.
          </p>
        </div>

        <div style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))',
          gap: 20,
        }}>
          {features.map(f => (
            <div key={f.title} className="card" style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
              <div style={{
                width: 44, height: 44, borderRadius: 10,
                background: 'var(--accent-glow)',
                border: '1px solid rgba(59,130,246,0.25)',
                display: 'flex', alignItems: 'center', justifyContent: 'center',
                color: 'var(--accent)',
              }}>
                {f.icon}
              </div>
              <h3 style={{ color: 'var(--text)' }}>{f.title}</h3>
              <p style={{ color: 'var(--text-dim)', fontSize: '0.9rem', lineHeight: 1.65 }}>{f.desc}</p>
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}
