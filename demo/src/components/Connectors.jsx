const connectors = [
  { name: 'Databricks', icon: '🔷', desc: 'Spark DataFrame auto-detection' },
  { name: 'Apache Airflow', icon: '🌀', desc: 'Success & failure callbacks' },
  { name: 'dbt', icon: '⚙️', desc: 'run_results.json parsing' },
  { name: 'AWS Glue', icon: '🟠', desc: 'Glue job wrappers' },
  { name: 'Prefect', icon: '🌊', desc: 'Flow & task hooks' },
  { name: 'Generic Python', icon: '🐍', desc: 'Decorator for any function' },
]

export default function Connectors() {
  return (
    <section style={{ padding: '80px 0' }}>
      <div className="container">
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 64, alignItems: 'center' }}>
          <div>
            <div className="section-label">Connectors</div>
            <h2 style={{ marginBottom: 16 }}>Works with the ETL tools you already use</h2>
            <p style={{ color: 'var(--text-dim)', lineHeight: 1.7, marginBottom: 24 }}>
              Jasus-Pulse ships first-class connectors for the six most common Python pipeline frameworks.
              Adding monitoring takes one import and one function call — no refactoring, no DAG changes.
            </p>
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.82rem', background: 'var(--bg2)', border: '1px solid var(--border)', borderRadius: 8, padding: '10px 14px', color: 'var(--text-dim)' }}>
              pip install jasus-pulse[all]
            </div>
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
            {connectors.map(c => (
              <div key={c.name} className="card" style={{ display: 'flex', alignItems: 'center', gap: 12, padding: '14px 16px' }}>
                <span style={{ fontSize: '1.4rem' }}>{c.icon}</span>
                <div>
                  <div style={{ fontWeight: 600, fontSize: '0.9rem' }}>{c.name}</div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>{c.desc}</div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  )
}
