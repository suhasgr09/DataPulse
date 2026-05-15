import { useState, useCallback, useRef } from 'react'
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, ReferenceLine,
} from 'recharts'
import { Play, AlertTriangle, CheckCircle, Zap, RotateCcw, Bell } from 'lucide-react'

const WARMUP_RUNS = 20
const BASE_ROW_COUNT = 1_200_000
const BASE_NULL_RATE = 0.003
const BASE_DURATION = 142

function randomNormal(mean, std) {
  const u = 1 - Math.random()
  const v = Math.random()
  return mean + std * Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v)
}

function generateRun(runIndex, injectAnomaly) {
  if (injectAnomaly) {
    return {
      run: runIndex + 1,
      rowCount: Math.round(BASE_ROW_COUNT * (0.42 + Math.random() * 0.1)),
      nullRate: parseFloat((0.18 + Math.random() * 0.05).toFixed(4)),
      durationSec: Math.round(randomNormal(BASE_DURATION * 2.1, 15)),
      anomaly: true,
    }
  }
  return {
    run: runIndex + 1,
    rowCount: Math.round(randomNormal(BASE_ROW_COUNT, 18000)),
    nullRate: parseFloat(Math.max(0, randomNormal(BASE_NULL_RATE, 0.0008)).toFixed(4)),
    durationSec: Math.round(randomNormal(BASE_DURATION, 8)),
    anomaly: false,
  }
}

const EXPLANATION = `Row count dropped 42% vs baseline (μ = 1,200,000 → got ~697,000).
Null rate in 'amount' column spiked to 18.3% (baseline < 0.5%).
Processing time doubled, suggesting the upstream export job truncated mid-write.

Suggested action: re-trigger the source export and verify file size before re-running.`

const CHANNELS = ['Slack #data-alerts', 'PagerDuty on-call', 'Teams webhook']

const MetricCard = ({ label, value, baseline, unit = '', anomaly }) => {
  const pct = baseline ? Math.abs((value - baseline) / baseline * 100) : 0
  const bad = anomaly && pct > 10
  const above = value > baseline
  const arrow = above ? '↑' : '↓'
  const direction = above ? 'above baseline' : 'below baseline'
  return (
    <div style={{
      background: bad ? 'rgba(239,68,68,0.07)' : 'var(--bg3)',
      border: `1px solid ${bad ? 'rgba(239,68,68,0.3)' : 'var(--border)'}`,
      borderRadius: 10, padding: '14px 18px',
      transition: 'all 0.3s',
    }}>
      <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginBottom: 4, textTransform: 'uppercase', letterSpacing: '0.06em' }}>{label}</div>
      <div style={{ fontSize: '1.3rem', fontWeight: 700, color: bad ? 'var(--red)' : 'var(--text)', fontFamily: 'var(--font-mono)' }}>
        {typeof value === 'number' && value > 1000 ? value.toLocaleString() : value}{unit}
      </div>
      {baseline && (
        <div style={{ fontSize: '0.72rem', color: bad ? 'var(--red)' : 'var(--text-muted)', marginTop: 3 }}>
          {bad ? `${arrow} ${pct.toFixed(0)}% ${direction}` : `≈ baseline (${(pct).toFixed(1)}% drift)`}
        </div>
      )}
    </div>
  )
}

const CustomTooltip = ({ active, payload, label }) => {
  if (!active || !payload?.length) return null
  const d = payload[0]?.payload
  return (
    <div style={{ background: 'var(--bg2)', border: '1px solid var(--border)', borderRadius: 8, padding: '10px 14px', fontSize: '0.8rem' }}>
      <div style={{ color: 'var(--text-muted)', marginBottom: 4 }}>Run #{label}</div>
      {payload.map(p => (
        <div key={p.dataKey} style={{ color: d?.anomaly ? 'var(--red)' : p.color }}>
          {p.name}: <b>{typeof p.value === 'number' && p.value > 1000 ? p.value.toLocaleString() : p.value}</b>
        </div>
      ))}
      {d?.anomaly && <div style={{ color: 'var(--red)', marginTop: 4, fontWeight: 600 }}>⚠ Anomaly detected</div>}
    </div>
  )
}

export default function InteractiveDemo() {
  const [runs, setRuns] = useState([])
  const [running, setRunning] = useState(false)
  const [phase, setPhase] = useState('idle') // idle | warmup | active | anomaly
  const [alerts, setAlerts] = useState([])
  const [activeTab, setActiveTab] = useState('row_count')
  const [explanation, setExplanation] = useState(null)
  const timerRef = useRef(null)

  const status = (() => {
    if (phase === 'idle') return { label: 'Not started', color: 'var(--text-muted)' }
    const n = runs.length
    if (n < WARMUP_RUNS) return { label: `Warmup ${n}/${WARMUP_RUNS}`, color: 'var(--yellow)' }
    return { label: 'Detection active', color: 'var(--green)' }
  })()

  const addRun = useCallback((injectAnomaly = false) => {
    setRuns(prev => {
      const run = generateRun(prev.length, injectAnomaly)
      const next = [...prev, run]

      if (injectAnomaly) {
        setTimeout(() => setPhase('anomaly'), 300)
        setTimeout(() => {
          setAlerts(a => [
            ...a,
            {
              id: Date.now(),
              severity: 'CRITICAL',
              message: 'Row count −42%, null rate ×61x above baseline',
              channels: CHANNELS,
              ts: new Date().toLocaleTimeString(),
            },
          ])
          setExplanation(EXPLANATION)
        }, 700)
      } else {
        setPhase(next.length < WARMUP_RUNS ? 'warmup' : 'active')
      }
      return next
    })
  }, [])

  const runOnce = () => {
    if (running) return
    setRunning(true)
    setTimeout(() => {
      addRun(false)
      setRunning(false)
    }, 600)
  }

  const runWarmup = () => {
    if (running) return
    setRunning(true)
    let i = runs.length
    const target = WARMUP_RUNS
    const tick = () => {
      if (i >= target) { setRunning(false); return }
      addRun(false)
      i++
      timerRef.current = setTimeout(tick, 120)
    }
    tick()
  }

  const injectAnomaly = () => {
    if (running || runs.length < WARMUP_RUNS) return
    setRunning(true)
    setTimeout(() => {
      addRun(true)
      setRunning(false)
    }, 600)
  }

  const reset = () => {
    clearTimeout(timerRef.current)
    setRunning(false)
    setRuns([])
    setPhase('idle')
    setAlerts([])
    setExplanation(null)
  }

  const latest = runs[runs.length - 1]
  const warmedUp = runs.length >= WARMUP_RUNS

  const tabs = [
    { key: 'row_count', label: 'Row count', dataKey: 'rowCount', color: '#3b82f6' },
    { key: 'null_rate', label: 'Null rate', dataKey: 'nullRate', color: '#06b6d4' },
    { key: 'duration', label: 'Duration (s)', dataKey: 'durationSec', color: '#a78bfa' },
  ]
  const activeTabDef = tabs.find(t => t.key === activeTab)

  return (
    <section id="demo" style={{ padding: '80px 0' }}>
      <div className="container">
        <div style={{ textAlign: 'center', marginBottom: 48 }}>
          <div className="section-label">Interactive demo</div>
          <h2>See anomaly detection in action</h2>
          <p style={{ color: 'var(--text-dim)', marginTop: 12 }}>
            Simulate a data pipeline, build a baseline, then inject an anomaly to see Jasus-Pulse fire.
          </p>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 340px', gap: 20 }}>
          {/* Left column */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            {/* Control bar */}
            <div className="card" style={{ display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, flex: 1 }}>
                <div className="pulse-dot" style={{ background: status.color }} />
                <span style={{ fontSize: '0.85rem', fontWeight: 600, color: status.color }}>{status.label}</span>
              </div>
              <button className="btn btn-ghost" onClick={runOnce} disabled={running || warmedUp} style={{ fontSize: '0.82rem', padding: '7px 14px' }}>
                <Play size={14} /> Run once
              </button>
              <button className="btn btn-ghost" onClick={runWarmup} disabled={running || warmedUp} style={{ fontSize: '0.82rem', padding: '7px 14px' }}>
                <Zap size={14} /> Complete warmup
              </button>
              <button
                className="btn btn-primary"
                onClick={injectAnomaly}
                disabled={running || !warmedUp || phase === 'anomaly'}
                style={{ fontSize: '0.82rem', padding: '7px 14px', background: warmedUp && phase !== 'anomaly' ? 'var(--red)' : undefined }}
              >
                <AlertTriangle size={14} /> Inject anomaly
              </button>
              <button className="btn btn-ghost" onClick={reset} style={{ fontSize: '0.82rem', padding: '7px 14px' }}>
                <RotateCcw size={14} />
              </button>
            </div>

            {/* Chart */}
            <div className="card">
              <div style={{ display: 'flex', gap: 6, marginBottom: 16 }}>
                {tabs.map(t => (
                  <button
                    key={t.key}
                    onClick={() => setActiveTab(t.key)}
                    style={{
                      padding: '5px 12px', borderRadius: 6, border: 'none', cursor: 'pointer', fontSize: '0.78rem', fontWeight: 600,
                      background: activeTab === t.key ? t.color + '22' : 'transparent',
                      color: activeTab === t.key ? t.color : 'var(--text-muted)',
                      borderBottom: activeTab === t.key ? `2px solid ${t.color}` : '2px solid transparent',
                      transition: 'all 0.15s',
                    }}
                  >
                    {t.label}
                  </button>
                ))}
              </div>

              {runs.length === 0 ? (
                <div style={{ height: 220, display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--text-muted)', fontSize: '0.9rem', flexDirection: 'column', gap: 10 }}>
                  <Play size={28} style={{ opacity: 0.3 }} />
                  Click "Run once" or "Complete warmup" to start
                </div>
              ) : (
                <ResponsiveContainer width="100%" height={220}>
                  <LineChart data={runs} margin={{ top: 5, right: 10, bottom: 0, left: 0 }}>
                    <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" />
                    <XAxis dataKey="run" tick={{ fill: 'var(--text-muted)', fontSize: 11 }} label={{ value: 'Run #', position: 'insideBottomRight', fill: 'var(--text-muted)', fontSize: 11, dy: 6 }} />
                    <YAxis tick={{ fill: 'var(--text-muted)', fontSize: 11 }} width={52} />
                    <Tooltip content={<CustomTooltip />} />
                    {warmedUp && (
                      <ReferenceLine x={WARMUP_RUNS} stroke="var(--yellow)" strokeDasharray="4 4"
                        label={{ value: 'Detection active', fill: 'var(--yellow)', fontSize: 10, position: 'insideTopLeft' }} />
                    )}
                    <Line
                      type="monotone" dataKey={activeTabDef.dataKey} name={activeTabDef.label}
                      stroke={activeTabDef.color} strokeWidth={2} dot={(props) => {
                        const { cx, cy, payload } = props
                        if (payload.anomaly) return <circle key={cx} cx={cx} cy={cy} r={5} fill="var(--red)" stroke="var(--red)" strokeWidth={2} />
                        return <circle key={cx} cx={cx} cy={cy} r={3} fill={activeTabDef.color} />
                      }}
                    />
                  </LineChart>
                </ResponsiveContainer>
              )}
            </div>

            {/* Latest metrics */}
            {latest && (
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3,1fr)', gap: 12 }}>
                <MetricCard label="Row count" value={latest.rowCount} baseline={BASE_ROW_COUNT} anomaly={latest.anomaly} />
                <MetricCard label="Null rate" value={(latest.nullRate * 100).toFixed(2)} unit="%" baseline={BASE_NULL_RATE * 100} anomaly={latest.anomaly} />
                <MetricCard label="Duration" value={latest.durationSec} unit="s" baseline={BASE_DURATION} anomaly={latest.anomaly} />
              </div>
            )}
          </div>

          {/* Right column — alert log + explanation */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            {/* Alert log */}
            <div className="card" style={{ flex: '0 0 auto' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 14 }}>
                <Bell size={16} color="var(--text-muted)" />
                <span style={{ fontWeight: 600, fontSize: '0.9rem' }}>Alert log</span>
                {alerts.length > 0 && <span className="badge badge-red" style={{ marginLeft: 'auto' }}>{alerts.length}</span>}
              </div>
              {alerts.length === 0 ? (
                <div style={{ color: 'var(--text-muted)', fontSize: '0.82rem', textAlign: 'center', padding: '20px 0' }}>
                  No alerts yet
                </div>
              ) : (
                alerts.map(a => (
                  <div key={a.id} style={{
                    background: 'rgba(239,68,68,0.07)', border: '1px solid rgba(239,68,68,0.25)',
                    borderRadius: 8, padding: '12px 14px', marginBottom: 8,
                  }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 6 }}>
                      <AlertTriangle size={13} color="var(--red)" />
                      <span className="badge badge-red" style={{ fontSize: '0.68rem' }}>{a.severity}</span>
                      <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)', marginLeft: 'auto' }}>{a.ts}</span>
                    </div>
                    <div style={{ fontSize: '0.8rem', color: 'var(--text-dim)', marginBottom: 8 }}>{a.message}</div>
                    <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>
                      Routed to: {a.channels.join(', ')}
                    </div>
                  </div>
                ))
              )}
            </div>

            {/* AI explanation */}
            <div className="card" style={{ flex: 1 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 14 }}>
                <span style={{ fontSize: '0.9rem' }}>🤖</span>
                <span style={{ fontWeight: 600, fontSize: '0.9rem' }}>AI explanation</span>
                {explanation && <span className="badge badge-blue" style={{ marginLeft: 'auto', fontSize: '0.65rem' }}>Claude</span>}
              </div>
              {explanation ? (
                <pre style={{
                  fontSize: '0.78rem', lineHeight: 1.7, color: 'var(--text-dim)',
                  whiteSpace: 'pre-wrap', wordBreak: 'break-word', fontFamily: 'inherit',
                }}>{explanation}</pre>
              ) : (
                <div style={{ color: 'var(--text-muted)', fontSize: '0.82rem', textAlign: 'center', padding: '20px 0' }}>
                  Inject an anomaly to see<br />AI-generated explanation
                </div>
              )}
            </div>

            {/* Run summary */}
            <div className="card">
              <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginBottom: 10, textTransform: 'uppercase', letterSpacing: '0.06em' }}>Run summary</div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                {[
                  { label: 'Total runs', value: runs.length },
                  { label: 'Warmup runs', value: Math.min(runs.length, WARMUP_RUNS) },
                  { label: 'Anomalies', value: runs.filter(r => r.anomaly).length },
                  { label: 'Alerts sent', value: alerts.length },
                ].map(r => (
                  <div key={r.label} style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.82rem' }}>
                    <span style={{ color: 'var(--text-muted)' }}>{r.label}</span>
                    <span style={{ fontWeight: 600, fontFamily: 'var(--font-mono)' }}>{r.value}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  )
}
