export default function InstallStrip() {
  return (
    <div style={{
      background: 'var(--bg2)',
      borderTop: '1px solid var(--border)',
      borderBottom: '1px solid var(--border)',
      padding: '20px 0',
    }}>
      <div className="container" style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 24, flexWrap: 'wrap' }}>
        <span style={{ color: 'var(--text-muted)', fontSize: '0.85rem' }}>Get started in seconds:</span>
        <div style={{
          display: 'flex', alignItems: 'center', gap: 12,
          background: 'var(--bg3)', border: '1px solid var(--border)',
          borderRadius: 8, padding: '8px 16px',
          fontFamily: 'var(--font-mono)', fontSize: '0.9rem', color: 'var(--text-dim)',
        }}>
          <span style={{ color: 'var(--text-muted)', userSelect: 'none' }}>$</span>
          <span>pip install jasus-pulse</span>
        </div>
        <span style={{ color: 'var(--text-muted)', fontSize: '0.85rem' }}>Python 3.12+ · MIT License</span>
      </div>
    </div>
  )
}
