import { useEffect, useState } from 'react'
import {
  Bot,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  Loader2,
  PenTool,
  Play,
  Radar,
  Search,
  Sparkles,
} from 'lucide-react'
import { api } from '../api/client'
import { asList, type Conversation, type NavView, type Platform, type SwarmRun } from '../types'

interface RadarViewProps {
  onNavigate: (view: NavView) => void
  onToast: (msg: string, type?: 'success' | 'error') => void
  refreshToken: number
}

const PLATFORMS: { id: Platform; label: string }[] = [
  { id: 'all', label: 'All' },
  { id: 'news', label: 'News' },
  { id: 'devto', label: 'Dev.to' },
  { id: 'arxiv', label: 'arXiv' },
  { id: 'hn', label: 'HN' },
  { id: 'github', label: 'GitHub' },
  { id: 'reddit', label: 'Reddit' },
  { id: 'rss', label: 'RSS' },
  { id: 'linkedin', label: 'LinkedIn' },
  { id: 'x', label: 'X' },
]

export function RadarView({ onNavigate, onToast, refreshToken }: RadarViewProps) {
  const [platform, setPlatform] = useState<Platform>('all')
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [runs, setRuns] = useState<SwarmRun[]>([])
  const [showSwarm, setShowSwarm] = useState(false)
  const [loading, setLoading] = useState(true)
  const [scanning, setScanning] = useState(false)
  const [researching, setResearching] = useState(false)
  const [drafting, setDrafting] = useState(false)
  const [turningPost, setTurningPost] = useState(false)

  const loadData = async () => {
    setLoading(true)
    try {
      const [convs, swarmRuns] = await Promise.all([
        api.getConversations(platform),
        api.getSwarmRuns().catch(() => []),
      ])
      setConversations(convs)
      setRuns(swarmRuns)
      if (convs.length > 0 && !convs.some((c) => c.id === selectedId)) {
        setSelectedId(convs[0].id)
      }
    } catch (err) {
      onToast(err instanceof Error ? err.message : 'Failed to load Radar', 'error')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadData()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [platform, refreshToken])

  const selected = conversations.find((c) => c.id === selectedId) || conversations[0] || null

  const handleRunAgents = async () => {
    setScanning(true)
    try {
      const run = await api.runSwarm({ sync_sources: true, max_items: 25 })
      setRuns((prev) => [run, ...prev.filter((r) => r.id !== run.id)])
      onToast('7-Agent Swarm finished scanning & drafting', 'success')
      await loadData()
    } catch (err) {
      onToast(err instanceof Error ? err.message : 'Agent scan failed', 'error')
    } finally {
      setScanning(false)
    }
  }

  const handleResearch = async () => {
    if (!selected) return
    setResearching(true)
    try {
      const updated = await api.researchConversation(selected.id)
      setConversations((prev) =>
        prev.map((c) => (c.id === selected.id ? { ...c, ...updated } : c))
      )
      onToast('Context brief updated', 'success')
    } catch (err) {
      onToast(err instanceof Error ? err.message : 'Context research failed', 'error')
    } finally {
      setResearching(false)
    }
  }

  const handleDraftReply = async () => {
    if (!selected) return
    setDrafting(true)
    try {
      await api.generateConversationDraft(selected.id)
      onToast('Reply draft added to Today queue', 'success')
      onNavigate('today')
    } catch (err) {
      onToast(err instanceof Error ? err.message : 'Failed to draft reply', 'error')
    } finally {
      setDrafting(false)
    }
  }

  const handleTurnIntoPost = async (targetPlatform: 'linkedin' | 'x') => {
    if (!selected) return
    setTurningPost(true)
    try {
      await api.turnConversationIntoPost(selected.id, targetPlatform)
      onToast(`Created ${targetPlatform.toUpperCase()} post in Studio`, 'success')
      onNavigate('studio')
    } catch (err) {
      onToast(err instanceof Error ? err.message : 'Failed to create Studio post', 'error')
    } finally {
      setTurningPost(false)
    }
  }

  const latestRun = runs[0] || null

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 12,
          flexWrap: 'wrap',
        }}
      >
        <div className="pill-bar">
          {PLATFORMS.map((p) => (
            <button
              key={p.id}
              className={`pill ${platform === p.id ? 'active' : ''}`}
              onClick={() => setPlatform(p.id)}
            >
              {p.label}
            </button>
          ))}
        </div>

        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <button
            type="button"
            className="btn btn-sm"
            onClick={() => setShowSwarm((s) => !s)}
          >
            <Bot size={14} />
            7-Agent Swarm Details
            {showSwarm ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
          </button>
          <button
            type="button"
            className="btn btn-primary"
            onClick={handleRunAgents}
            disabled={scanning}
          >
            {scanning ? <Loader2 size={15} className="spin" /> : <Play size={15} />}
            {scanning ? 'Running Agents...' : 'Find Conversations & Run Agents'}
          </button>
        </div>
      </div>

      {showSwarm && (
        <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <strong style={{ fontSize: 14 }}>7-Agent Swarm Pipeline</strong>
            <span className="badge">
              {latestRun ? `Run #${latestRun.id} · ${latestRun.status}` : 'No runs yet'}
            </span>
          </div>
          {latestRun?.steps?.length ? (
            <div
              style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))',
                gap: 10,
              }}
            >
              {latestRun.steps.map((step, i) => (
                <div
                  key={`${step.agent_name}-${i}`}
                  style={{
                    padding: '10px 12px',
                    borderRadius: 8,
                    background: 'var(--bg-surface-elevated)',
                    border: '1px solid var(--border-subtle)',
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                    <span style={{ fontSize: 12.5, fontWeight: 600 }}>{step.agent_name}</span>
                    <CheckCircle2 size={13} color="var(--success)" />
                  </div>
                  {step.summary && (
                    <div style={{ fontSize: 11.5, color: 'var(--text-secondary)', marginTop: 4 }}>
                      {step.summary}
                    </div>
                  )}
                </div>
              ))}
            </div>
          ) : (
            <div style={{ fontSize: 13, color: 'var(--text-secondary)' }}>
              Click &quot;Find Conversations &amp; Run Agents&quot; to run all 7 agents.
            </div>
          )}
        </div>
      )}

      {loading ? (
        <div className="card" style={{ padding: 40, textAlign: 'center', color: 'var(--text-secondary)' }}>
          <Loader2 size={20} className="spin" />
        </div>
      ) : conversations.length === 0 ? (
        <div className="empty-state">
          <Radar size={28} />
          <h3>No conversations in Radar yet</h3>
          <p>Run your 7 AI agents to scan Reddit, Hacker News, GitHub, and RSS feeds.</p>
          <button className="btn btn-primary" onClick={handleRunAgents} disabled={scanning}>
            Find Conversations &amp; Run Agents
          </button>
        </div>
      ) : (
        <div className="split-pane">
          <div className="list-stack" style={{ maxHeight: '72vh', overflowY: 'auto', paddingRight: 4 }}>
            {conversations.map((conv) => (
              <button
                key={conv.id}
                className={`list-item ${selected?.id === conv.id ? 'selected' : ''}`}
                onClick={() => setSelectedId(conv.id)}
              >
                <div
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    marginBottom: 6,
                  }}
                >
                  <span className="badge badge-info">{conv.platform.toUpperCase()}</span>
                  {typeof conv.relevance_score === 'number' && (
                    <span className="badge badge-success">
                      {Math.round(conv.relevance_score * (conv.relevance_score <= 1 ? 100 : 1))}% fit
                    </span>
                  )}
                </div>
                <div style={{ fontSize: 13.5, fontWeight: 600, marginBottom: 3 }}>
                  {conv.title || conv.content.slice(0, 72)}
                </div>
                <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
                  {conv.author_name || conv.author_handle || 'Unknown author'}
                </div>
              </button>
            ))}
          </div>

          {selected && (
            <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
              <div
                style={{
                  display: 'flex',
                  alignItems: 'flex-start',
                  justifyContent: 'space-between',
                  gap: 12,
                  flexWrap: 'wrap',
                }}
              >
                <div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 6 }}>
                    <span className="badge badge-info">{selected.platform.toUpperCase()}</span>
                    {asList(selected.topics).map((topic, idx) => (
                      <span key={idx} className="badge">
                        {topic}
                      </span>
                    ))}
                  </div>
                  <h3 style={{ margin: 0, fontSize: 17 }}>{selected.title || 'Captured Post'}</h3>
                  <div style={{ fontSize: 12.5, color: 'var(--text-secondary)', marginTop: 3 }}>
                    By {selected.author_name || 'Unknown'}{' '}
                    {selected.author_handle ? `(${selected.author_handle})` : ''}
                  </div>
                </div>

                <div style={{ display: 'flex', gap: 8 }}>
                  <button
                    type="button"
                    className="btn btn-sm"
                    onClick={handleResearch}
                    disabled={researching}
                  >
                    {researching ? <Loader2 size={13} className="spin" /> : <Search size={13} />}
                    Research Context
                  </button>
                  {selected.url && (
                    <a
                      href={selected.url}
                      target="_blank"
                      rel="noreferrer"
                      className="btn btn-sm"
                      style={{ textDecoration: 'none' }}
                    >
                      Source <ExternalLink size={13} />
                    </a>
                  )}
                </div>
              </div>

              {selected.relevance_reason && (
                <div
                  style={{
                    padding: '10px 12px',
                    borderRadius: 8,
                    background: 'var(--accent-soft)',
                    fontSize: 13,
                  }}
                >
                  <strong>Why it matters:</strong> {selected.relevance_reason}
                </div>
              )}

              {selected.context_brief && (
                <div
                  style={{
                    padding: '10px 12px',
                    borderRadius: 8,
                    background: 'var(--info-soft)',
                    fontSize: 13,
                    whiteSpace: 'pre-wrap',
                  }}
                >
                  <strong>Context Brief:</strong> {selected.context_brief}
                </div>
              )}

              <div
                style={{
                  padding: 14,
                  borderRadius: 8,
                  background: 'var(--bg-surface-elevated)',
                  fontSize: 13.5,
                  whiteSpace: 'pre-wrap',
                  maxHeight: 240,
                  overflowY: 'auto',
                }}
              >
                {selected.content}
              </div>

              <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', paddingTop: 4 }}>
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={handleDraftReply}
                  disabled={drafting}
                >
                  {drafting ? <Loader2 size={14} className="spin" /> : <Sparkles size={14} />}
                  Draft Reply
                </button>
                <button
                  type="button"
                  className="btn"
                  onClick={() => handleTurnIntoPost('linkedin')}
                  disabled={turningPost}
                >
                  {turningPost ? <Loader2 size={14} className="spin" /> : <PenTool size={14} />}
                  Turn into LinkedIn Post
                </button>
                <button
                  type="button"
                  className="btn"
                  onClick={() => handleTurnIntoPost('x')}
                  disabled={turningPost}
                >
                  Turn into X Thread
                </button>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
