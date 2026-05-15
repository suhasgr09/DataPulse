import { Activity, GitFork, ArrowRight } from 'lucide-react'

export default function Hero() {
  return (
    <section style={{ paddingTop: 140, paddingBottom: 80, textAlign: 'center', position: 'relative', overflow: 'hidden' }}>
      {/* Background glow */}
      <div style={{
        position: 'absolute', top: '10%', left: '50%', transform: 'translateX(-50%)',
        width: 600, height: 400,
        background: 'radial-gradient(ellipse, rgba(59,130,246,0.08) 0%, transparent 70%)',
        pointerEvents: 'none',
      }} />

      <div className="container" style={{ position: 'relative' }}>
        <div className="badge badge-blue" style={{ marginBottom: 24 }}>
          <Activity size={12} />
          ETL-Agnostic Anomaly Detection
        </div>

        <h1 style={{ marginBottom: 20 }}>
          Stop chasing bad data.<br />
          <span className="gradient-text">Let your pipelines report themselves.</span>
        </h1>

        <p style={{ fontSize: '1.15rem', color: 'var(--text-dim)', maxWidth: 560, margin: '0 auto 36px', lineHeight: 1.7 }}>
          Jasus-Pulse learns your pipeline's normal behavior, detects anomalies automatically,
          and routes AI-powered alerts through Slack, PagerDuty, and Teams — without changing your ETL code.
        </p>

        <div style={{ display: 'flex', gap: 12, justifyContent: 'center', flexWrap: 'wrap' }}>
          <a href="#demo" className="btn btn-primary" style={{ padding: '12px 28px', fontSize: '1rem' }}>
            Try the interactive demo <ArrowRight size={16} />
          </a>
          <a
            href="https://github.com/suhasgr09/jasus-pulse"
            target="_blank"
            rel="noreferrer"
            className="btn btn-ghost"
            style={{ padding: '12px 28px', fontSize: '1rem' }}
          >
            <GitFork size={16} /> View on GitHub
          </a>
        </div>

        {/* Stats strip */}
        <div style={{
          display: 'flex', justifyContent: 'center', gap: 48, marginTop: 64,
          flexWrap: 'wrap',
        }}>
          {[
            { value: '6', label: 'ETL connectors' },
            { value: '5', label: 'Alert channels' },
            { value: '3', label: 'Storage backends' },
            { value: 'MIT', label: 'License' },
          ].map(s => (
            <div key={s.label} style={{ textAlign: 'center' }}>
              <div style={{ fontSize: '1.75rem', fontWeight: 800, color: 'var(--accent)', letterSpacing: '-0.02em' }}>{s.value}</div>
              <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.08em', marginTop: 2 }}>{s.label}</div>
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}
