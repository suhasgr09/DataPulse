import { Activity, GitFork } from 'lucide-react'

export default function Footer() {
  return (
    <footer style={{
      borderTop: '1px solid var(--border)', padding: '40px 0',
      background: 'var(--bg2)', color: 'var(--text-muted)',
    }}>
      <div className="container" style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 16 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <Activity size={18} color="var(--accent)" />
          <span style={{ fontWeight: 700, color: 'var(--text-dim)' }}>jasus-pulse</span>
          <span style={{ fontSize: '0.82rem' }}>— MIT License</span>
        </div>
        <div style={{ display: 'flex', gap: 24, fontSize: '0.85rem' }}>
          <span>Built by Suhas Gorur Ravi Kumar</span>
          <a
            href="https://github.com/suhasgr09/jasus-pulse"
            target="_blank"
            rel="noreferrer"
            style={{ display: 'flex', alignItems: 'center', gap: 6, color: 'var(--text-dim)' }}
          >
            <GitFork size={15} /> GitHub
          </a>
        </div>
      </div>
    </footer>
  )
}
