import { Activity } from 'lucide-react'

export default function Navbar() {
  return (
    <nav style={{
      position: 'fixed', top: 0, left: 0, right: 0, zIndex: 100,
      background: 'rgba(10,14,26,0.85)', backdropFilter: 'blur(12px)',
      borderBottom: '1px solid var(--border)',
    }}>
      <div className="container" style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', height: 60 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <Activity size={22} color="var(--accent)" />
          <span style={{ fontWeight: 700, fontSize: '1rem', letterSpacing: '-0.01em' }}>
            jasus<span style={{ color: 'var(--accent)' }}>-pulse</span>
          </span>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <a href="#features" className="btn btn-ghost" style={{ padding: '6px 14px', fontSize: '0.85rem' }}>Features</a>
          <a href="#how-it-works" className="btn btn-ghost" style={{ padding: '6px 14px', fontSize: '0.85rem' }}>How it works</a>
          <a href="#demo" className="btn btn-primary" style={{ padding: '6px 16px', fontSize: '0.85rem' }}>Try the demo</a>
        </div>
      </div>
    </nav>
  )
}
