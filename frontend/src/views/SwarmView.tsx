import { useEffect, useState } from 'react'
import { Bot, CheckCircle2, Clock, Loader2, Play, XCircle } from 'lucide-react'
import { api } from '../api/client'
import type { AgentStep, SwarmRun } from '../types'

interface SwarmViewProps {
  onToast: (msg: string, type?: 'success' | 'error') => void
}

const AGENT_CATALOG: { key: string; name: string; role: string }[] = [
  {
    key: 'domain_intelligence',
    name: 'Domain Intelligence',
    role: 'Analyzes user profile, clusters industry trends, and extracts topic signals.',
  },
  {
    key: 'people_discovery',
    name: 'People Discovery',
    role: 'Identifies relevant founders, engineers, researchers, and communities.',
  },
  {
    key: 'conversation_intelligence',
    name: 'Conversation Intelligence',
    role: 'Surfaces high-leverage debates, questions, and differing opinions.',
  },
  {
    key: 'context_research',
    name: 'Context Research',
    role: 'Builds context briefs on authors, viewpoints, and shared interests.',
  },
  {
    key: 'communication',
    name: 'Communication',
    role: 'Drafts authentic, value-first replies and connection notes using feedback memory.',
  },
  {
    key: 'personal_branding',
    name: 'Personal Branding',
    role: 'Generates LinkedIn posts, X threads, and technical discussion starters.',
  },
  {
    key: 'relationship_intelligence',
    name: 'Relationship Intelligence',
    role: 'Tracks relationship stages, interaction history, and follow-up opportunities.',
  },
]

export function SwarmView({ onToast }: SwarmViewProps) {
  const [runs, setRuns] = useState<SwarmRun[]>([])
  const [syncSources, setSyncSources] = useState(true)
  const [loading, setLoading] = useState(true)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const loadRuns = async () => {
    setLoading(true)
    setError(null)
    try {
      const data = await api.getSwarmRuns()
      setRuns(data)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load swarm runs')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadRuns()
  }, [])

  const handleRunSwarm = async () => {
    setRunning(true)
    setError(null)
    try {
      const run = await api.runSwarm({ sync_sources: syncSources, max_items: 25 })
      setRuns((prev) => [run, ...prev.filter((r) => r.id !== run.id)])
      onToast('7-Agent Swarm run completed', 'success')
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Swarm run failed'
      setError(msg)
      onToast(msg, 'error')
    } finally {
      setRunning(false)
    }
  }

  const latestRun = runs[0] || null
  const stepByAgent: Record<string, AgentStep> = {}
  if (latestRun?.steps) {
    for (const s of latestRun.steps) {
      stepByAgent[s.agent_name] = s
    }
  }

  return (
    <div>
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 12,
          flexWrap: 'wrap',
          marginBottom: 20,
        }}
      >
        <div>
          <h3 style={{ margin: 0, fontSize: 18 }}>7-Agent Swarm Orchestrator</h3>
          <p style={{ margin: '4px 0 0', fontSize: 13, color: 'var(--text-secondary)' }}>
            Coordinate all 7 specialized intelligence agents end-to-end with one click.
          </p>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          <label
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 6,
              fontSize: 13,
              color: 'var(--text-secondary)',
              cursor: 'pointer',
            }}
          >
            <input
              type="checkbox"
              checked={syncSources}
              onChange={(e) => setSyncSources(e.target.checked)}
            />
            Sync live sources first
          </label>

          <button className="btn btn-primary" onClick={handleRunSwarm} disabled={running}>
            {running ? <Loader2 size={15} className="spin" /> : <Play size={15} />}
            {running ? 'Running 7-Agent Swarm...' : 'Run 7-Agent Swarm'}
          </button>
        </div>
      </div>

      {error && <div className="error-banner">{error}</div>}

      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(290px, 1fr))',
          gap: 14,
          marginBottom: 22,
        }}
      >
        {AGENT_CATALOG.map((agent, idx) => {
          const step = stepByAgent[agent.key] || stepByAgent[agent.name]
          const status = running ? 'running' : step?.status || 'idle'
          return (
            <div key={agent.key} className="card" style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <span className="badge badge-accent">#{idx + 1}</span>
                  <strong style={{ fontSize: 14 }}>{agent.name}</strong>
                </div>
                <span
                  className={`badge ${
                    status === 'completed' || status === 'done'
                      ? 'badge-success'
                      : status === 'failed' || status === 'error'
                      ? 'badge-danger'
                      : status === 'running'
                      ? 'badge-warning'
                      : ''
                  }`}
                >
                  {status === 'completed' || status === 'done' ? (
                    <CheckCircle2 size={12} />
                  ) : status === 'failed' || status === 'error' ? (
                    <XCircle size={12} />
                  ) : status === 'running' ? (
                    <Loader2 size={12} className="spin" />
                  ) : (
                    <Clock size={12} />
                  )}
                  {status}
                </span>
              </div>

              <div style={{ fontSize: 12.5, color: 'var(--text-secondary)' }}>{agent.role}</div>

              {step && (
                <div
                  style={{
                    marginTop: 'auto',
                    padding: '8px 10px',
                    borderRadius: 8,
                    background: 'var(--bg-surface-elevated)',
                    fontSize: 12,
                  }}
                >
                  {typeof step.output_count === 'number' && (
                    <div style={{ fontWeight: 600, marginBottom: 2 }}>
                      Outputs: {step.output_count}
                    </div>
                  )}
                  {step.summary && (
                    <div style={{ color: 'var(--text-secondary)' }}>{step.summary}</div>
                  )}
                </div>
              )}
            </div>
          )
        })}
      </div>

      <div className="card">
        <h4 style={{ margin: '0 0 12px', fontSize: 15 }}>Recent Swarm Runs</h4>
        {loading ? (
          <div style={{ padding: 20, color: 'var(--text-secondary)', fontSize: 13 }}>
            Loading run history...
          </div>
        ) : runs.length === 0 ? (
          <div className="empty-state" style={{ padding: '24px 16px' }}>
            <Bot size={24} />
            <p style={{ marginTop: 8 }}>No swarm runs recorded yet. Click "Run 7-Agent Swarm" above.</p>
          </div>
        ) : (
          <div className="list-stack">
            {runs.map((run) => (
              <div
                key={run.id}
                style={{
                  padding: '12px 14px',
                  borderRadius: 10,
                  background: 'var(--bg-surface-elevated)',
                  border: '1px solid var(--border-subtle)',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 10 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <strong style={{ fontSize: 13.5 }}>Run #{run.id}</strong>
                    <span
                      className={`badge ${
                        run.status === 'completed' ? 'badge-success' : 'badge-warning'
                      }`}
                    >
                      {run.status}
                    </span>
                    <span className="badge">{run.steps?.length || 0} agents</span>
                  </div>
                  {run.started_at && (
                    <span style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                      {new Date(run.started_at).toLocaleString()}
                    </span>
                  )}
                </div>
                {run.summary && (
                  <div style={{ fontSize: 12.5, color: 'var(--text-secondary)', marginTop: 6 }}>
                    {run.summary}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
