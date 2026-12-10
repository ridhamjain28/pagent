import { useEffect, useState } from 'react'
import {
  RefreshCw,
  TrendingUp,
  MessageSquare,
  Users,
  Sparkles,
  ArrowRight,
  Loader2,
  AlertCircle,
  Bot,
  Wand2,
} from 'lucide-react'
import { api } from '../api/client'
import type { BriefingData, Conversation, NavView, TrendItem } from '../types'

interface BriefingViewProps {
  onNavigate: (view: NavView) => void
  onOpenIntake: () => void
  onToast: (msg: string, type?: 'success' | 'error') => void
}

export function BriefingView({ onNavigate, onOpenIntake, onToast }: BriefingViewProps) {
  const [briefing, setBriefing] = useState<BriefingData | null>(null)
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [loading, setLoading] = useState(true)
  const [syncing, setSyncing] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const loadData = async () => {
    setLoading(true)
    setError(null)
    try {
      const [b, convs] = await Promise.all([api.getBriefing(), api.getConversations()])
      setBriefing(b)
      setConversations(convs)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load briefing')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadData()
  }, [])

  const handleSync = async () => {
    setSyncing(true)
    try {
      const res = await api.syncSources()
      const count = res.conversations_created ?? res.synced ?? 0
      onToast(res.message || `Synced sources (${count} new items)`, 'success')
      await loadData()
    } catch (err) {
      onToast(err instanceof Error ? err.message : 'Sync failed', 'error')
    } finally {
      setSyncing(false)
    }
  }

  const topOpportunities =
    briefing?.top_opportunities && briefing.top_opportunities.length > 0
      ? briefing.top_opportunities
      : [...conversations]
          .sort((a, b) => (b.relevance_score ?? 0) - (a.relevance_score ?? 0))
          .slice(0, 5)
          .map((c) => ({
            conversation_id: c.id,
            title: c.title || c.content.slice(0, 80),
            platform: c.platform,
            author: c.author_name || c.author_handle,
            relevance_score: c.relevance_score,
            relevance_reason: c.relevance_reason,
            url: c.url,
          }))

  return (
    <div>
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          marginBottom: 20,
          gap: 12,
          flexWrap: 'wrap',
        }}
      >
        <div>
          <h3 style={{ margin: 0, fontSize: 18 }}>Daily Intelligence Pulse</h3>
          <p style={{ margin: '4px 0 0', fontSize: 13, color: 'var(--text-secondary)' }}>
            Live industry signals, high-leverage conversations, and relationship opportunities.
          </p>
        </div>

        <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
          <button className="btn" onClick={onOpenIntake}>
            <Wand2 size={15} />
            Tell pagent About You
          </button>
          <button className="btn" onClick={() => onNavigate('swarm')}>
            <Bot size={15} />
            Agent Swarm
          </button>
          <button className="btn btn-primary" onClick={handleSync} disabled={syncing}>
            {syncing ? <Loader2 size={15} className="spin" /> : <RefreshCw size={15} />}
            {syncing ? 'Syncing Sources...' : 'Sync Sources'}
          </button>
        </div>
      </div>

      {error && (
        <div className="error-banner">
          <span style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <AlertCircle size={16} />
            {error}
          </span>
          <button className="btn btn-sm" onClick={loadData}>
            Retry
          </button>
        </div>
      )}

      {loading && !briefing ? (
        <div className="card" style={{ padding: 40, textAlign: 'center', color: 'var(--text-secondary)' }}>
          <Loader2 size={22} className="spin" style={{ marginBottom: 8 }} />
          <div>Loading intelligence briefing...</div>
        </div>
      ) : (
        <>
          <div className="grid-stats">
            <div className="card stat-card">
              <div className="stat-label">
                <span>Conversations</span>
                <MessageSquare size={15} />
              </div>
              <div className="stat-value">
                {briefing?.stats?.total_conversations ?? conversations.length}
              </div>
            </div>

            <div className="card stat-card">
              <div className="stat-label">
                <span>Pending Drafts</span>
                <Sparkles size={15} />
              </div>
              <div className="stat-value">{briefing?.stats?.pending_drafts ?? 0}</div>
            </div>

            <div className="card stat-card">
              <div className="stat-label">
                <span>People Discovered</span>
                <Users size={15} />
              </div>
              <div className="stat-value">{briefing?.stats?.total_people ?? 0}</div>
            </div>

            <div className="card stat-card">
              <div className="stat-label">
                <span>Branding Ideas</span>
                <TrendingUp size={15} />
              </div>
              <div className="stat-value">{briefing?.stats?.branding_ideas ?? 0}</div>
            </div>
          </div>

          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))',
              gap: 18,
              marginBottom: 20,
            }}
          >
            <div className="card">
              <h4 style={{ margin: '0 0 10px', fontSize: 15 }}>Executive Briefing</h4>
              <p
                style={{
                  margin: 0,
                  fontSize: 13.5,
                  color: 'var(--text-secondary)',
                  whiteSpace: 'pre-wrap',
                }}
              >
                {briefing?.summary ||
                  'Your private workspace is fresh and empty! Click "Tell pagent About You" to set up your profile, or "Agent Swarm" to let your 7 AI helpers explore.'}
              </p>
            </div>

            <div className="card">
              <h4 style={{ margin: '0 0 12px', fontSize: 15 }}>Emerging Industry Trends</h4>
              {!briefing?.top_trends || briefing.top_trends.length === 0 ? (
                <p style={{ margin: 0, fontSize: 13, color: 'var(--text-muted)' }}>
                  Sync sources to cluster emerging topics across your feeds.
                </p>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                  {briefing.top_trends.map((t, idx) => {
                    const trend: TrendItem = typeof t === 'string' ? { topic: t } : t
                    return (
                      <div
                        key={`${trend.topic}-${idx}`}
                        style={{
                          display: 'flex',
                          alignItems: 'flex-start',
                          justifyContent: 'space-between',
                          gap: 10,
                          padding: '8px 10px',
                          borderRadius: 9,
                          background: 'var(--bg-surface-elevated)',
                        }}
                      >
                        <div>
                          <div style={{ fontSize: 13.5, fontWeight: 600 }}>{trend.topic}</div>
                          {trend.summary && (
                            <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginTop: 2 }}>
                              {trend.summary}
                            </div>
                          )}
                        </div>
                        {typeof trend.count === 'number' && (
                          <span className="badge badge-accent">{trend.count} mentions</span>
                        )}
                      </div>
                    )
                  })}
                </div>
              )}
            </div>
          </div>

          <div className="card">
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                marginBottom: 14,
              }}
            >
              <h4 style={{ margin: 0, fontSize: 15 }}>Top Conversation Opportunities</h4>
              <button
                className="btn btn-ghost btn-sm"
                onClick={() => onNavigate('conversations')}
              >
                View All <ArrowRight size={14} />
              </button>
            </div>

            {topOpportunities.length === 0 ? (
              <div className="empty-state" style={{ padding: '28px 16px' }}>
                <h3>Ready when you are!</h3>
                <p style={{ marginBottom: 14 }}>
                  No opportunities yet. Start by telling pagent about yourself or running your 7 AI
                  agents.
                </p>
                <div style={{ display: 'flex', justifyContent: 'center', gap: 10, flexWrap: 'wrap' }}>
                  <button className="btn btn-sm" onClick={onOpenIntake}>
                    Tell pagent About Yourself
                  </button>
                  <button
                    className="btn btn-primary btn-sm"
                    onClick={() => onNavigate('swarm')}
                  >
                    Run Your 7 AI Agents
                  </button>
                </div>
              </div>
            ) : (
              <div className="list-stack">
                {topOpportunities.map((opp) => (
                  <div
                    key={opp.conversation_id}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      gap: 14,
                      padding: '12px 14px',
                      borderRadius: 10,
                      background: 'var(--bg-surface-elevated)',
                      border: '1px solid var(--border-subtle)',
                    }}
                  >
                    <div style={{ minWidth: 0 }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 4 }}>
                        <span className="badge badge-info">{opp.platform.toUpperCase()}</span>
                        {opp.author && (
                          <span style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
                            {opp.author}
                          </span>
                        )}
                        {typeof opp.relevance_score === 'number' && (
                          <span className="badge badge-success">
                            {Math.round(opp.relevance_score * (opp.relevance_score <= 1 ? 100 : 1))}% fit
                          </span>
                        )}
                      </div>
                      <div
                        style={{
                          fontSize: 14,
                          fontWeight: 600,
                          overflow: 'hidden',
                          textOverflow: 'ellipsis',
                          whiteSpace: 'nowrap',
                        }}
                      >
                        {opp.title || 'Untitled conversation'}
                      </div>
                      {opp.relevance_reason && (
                        <div style={{ fontSize: 12.5, color: 'var(--text-secondary)', marginTop: 3 }}>
                          {opp.relevance_reason}
                        </div>
                      )}
                    </div>
                    <button
                      className="btn btn-sm"
                      onClick={() => onNavigate('conversations')}
                    >
                      Open
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </>
      )}
    </div>
  )
}
