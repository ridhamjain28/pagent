import { useEffect, useState } from 'react'
import {
  Brain,
  Check,
  Copy,
  ExternalLink,
  Loader2,
  MessageSquare,
  PlusCircle,
  Search,
  Sparkles,
  Trash2,
} from 'lucide-react'
import { api } from '../api/client'
import type { Conversation, Draft, FeedbackMemorySummary, Platform } from '../types'

interface ConversationsViewProps {
  onOpenCapture: () => void
  onToast: (msg: string, type?: 'success' | 'error') => void
  refreshToken: number
}

const PLATFORMS: { id: Platform; label: string }[] = [
  { id: 'all', label: 'All' },
  { id: 'reddit', label: 'Reddit' },
  { id: 'hn', label: 'Hacker News' },
  { id: 'rss', label: 'RSS' },
  { id: 'github', label: 'GitHub' },
  { id: 'linkedin', label: 'LinkedIn' },
  { id: 'x', label: 'X' },
]

export function ConversationsView({
  onOpenCapture,
  onToast,
  refreshToken,
}: ConversationsViewProps) {
  const [platform, setPlatform] = useState<Platform>('all')
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [draftsByConv, setDraftsByConv] = useState<Record<number, Draft>>({})
  const [memory, setMemory] = useState<FeedbackMemorySummary | null>(null)
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [draftText, setDraftText] = useState('')
  const [feedbackNote, setFeedbackNote] = useState('')
  const [loading, setLoading] = useState(true)
  const [working, setWorking] = useState(false)
  const [researching, setResearching] = useState(false)
  const [copied, setCopied] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const loadData = async () => {
    setLoading(true)
    setError(null)
    try {
      const [convs, drafts, mem] = await Promise.all([
        api.getConversations(platform),
        api.getDrafts(),
        api.getFeedbackMemory().catch(() => null),
      ])
      setConversations(convs)
      setMemory(mem)
      const map: Record<number, Draft> = {}
      for (const d of drafts) {
        if (!map[d.conversation_id] || d.status === 'pending') {
          map[d.conversation_id] = d
        }
      }
      for (const c of convs) {
        if (c.latest_draft) map[c.id] = c.latest_draft
        else if (c.drafts && c.drafts.length > 0) map[c.id] = c.drafts[0]
      }
      setDraftsByConv(map)

      if (convs.length > 0) {
        const current = convs.find((c) => c.id === selectedId) || convs[0]
        setSelectedId(current.id)
        setDraftText(map[current.id]?.content || '')
      } else {
        setSelectedId(null)
        setDraftText('')
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load conversations')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadData()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [platform, refreshToken])

  const selected = conversations.find((c) => c.id === selectedId) || null
  const activeDraft = selected ? draftsByConv[selected.id] || null : null

  const handleSelect = (conv: Conversation) => {
    setSelectedId(conv.id)
    setDraftText(draftsByConv[conv.id]?.content || '')
    setFeedbackNote('')
    setCopied(false)
  }

  const handleResearchContext = async () => {
    if (!selected) return
    setResearching(true)
    try {
      const updated = await api.researchConversation(selected.id)
      setConversations((prev) =>
        prev.map((c) => (c.id === selected.id ? { ...c, ...updated } : c))
      )
      onToast('Context Research Agent completed brief', 'success')
    } catch (err) {
      onToast(err instanceof Error ? err.message : 'Context research failed', 'error')
    } finally {
      setResearching(false)
    }
  }

  const handleGenerateDraft = async () => {
    if (!selected) return
    setWorking(true)
    try {
      const draft = await api.generateConversationDraft(selected.id)
      setDraftsByConv((prev) => ({ ...prev, [selected.id]: draft }))
      setDraftText(draft.content)
      onToast('Generated new reply draft', 'success')
    } catch (err) {
      onToast(err instanceof Error ? err.message : 'Failed to generate draft', 'error')
    } finally {
      setWorking(false)
    }
  }

  const handleUpdateDraft = async (status?: 'approved' | 'dismissed' | 'pending') => {
    if (!selected || !activeDraft) return
    setWorking(true)
    const wasEdited = draftText.trim() !== activeDraft.content.trim()
    try {
      const updated = await api.updateDraft(activeDraft.id, {
        content: draftText,
        ...(status ? { status } : {}),
        ...(feedbackNote.trim() ? { feedback_note: feedbackNote.trim() } : {}),
        was_edited: wasEdited,
      })
      setDraftsByConv((prev) => ({ ...prev, [selected.id]: updated }))
      setFeedbackNote('')
      const mem = await api.getFeedbackMemory().catch(() => null)
      if (mem) setMemory(mem)
      onToast(
        status === 'approved'
          ? 'Draft approved & feedback learned'
          : status === 'dismissed'
          ? 'Draft dismissed & feedback logged'
          : 'Draft saved',
        'success'
      )
    } catch (err) {
      onToast(err instanceof Error ? err.message : 'Failed to update draft', 'error')
    } finally {
      setWorking(false)
    }
  }

  const handleCopy = async () => {
    if (!draftText.trim()) return
    await navigator.clipboard.writeText(draftText)
    setCopied(true)
    onToast('Copied reply to clipboard', 'success')
    setTimeout(() => setCopied(false), 1800)
  }

  return (
    <div>
      {memory && (
        <div
          className="card"
          style={{
            marginBottom: 16,
            padding: '12px 16px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: 12,
            flexWrap: 'wrap',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <Brain size={17} color="var(--accent-hover)" />
            <span style={{ fontSize: 13.5, fontWeight: 600 }}>Learned Style & Feedback</span>
            <span className="badge badge-success">{memory.approved_count} approved</span>
            <span className="badge badge-info">{memory.edited_count} edited</span>
            <span className="badge badge-danger">{memory.dismissed_count} dismissed</span>
          </div>
          {memory.recent_lessons && memory.recent_lessons.length > 0 && (
            <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
              Latest:{' '}
              {typeof memory.recent_lessons[0] === 'string'
                ? memory.recent_lessons[0]
                : memory.recent_lessons[0].feedback_note ||
                  memory.recent_lessons[0].lesson ||
                  'Style preference recorded'}
            </div>
          )}
        </div>
      )}

      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 12,
          flexWrap: 'wrap',
          marginBottom: 18,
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

        <button className="btn btn-primary btn-sm" onClick={onOpenCapture}>
          <PlusCircle size={14} />
          Capture LinkedIn / X Post
        </button>
      </div>

      {error && <div className="error-banner">{error}</div>}

      {loading ? (
        <div className="card" style={{ padding: 40, textAlign: 'center', color: 'var(--text-secondary)' }}>
          <Loader2 size={20} className="spin" />
          <div style={{ marginTop: 8 }}>Loading conversations...</div>
        </div>
      ) : conversations.length === 0 ? (
        <div className="empty-state">
          <MessageSquare size={28} />
          <h3>No conversations found</h3>
          <p>Sync your Reddit/HN/GitHub/RSS sources or capture a LinkedIn/X post.</p>
          <button className="btn btn-primary" onClick={onOpenCapture}>
            Capture LinkedIn / X Post
          </button>
        </div>
      ) : (
        <div className="split-pane">
          <div className="list-stack" style={{ maxHeight: '72vh', overflowY: 'auto', paddingRight: 4 }}>
            {conversations.map((conv) => {
              const draft = draftsByConv[conv.id]
              return (
                <button
                  key={conv.id}
                  className={`list-item ${conv.id === selectedId ? 'selected' : ''}`}
                  onClick={() => handleSelect(conv)}
                >
                  <div
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      gap: 6,
                      marginBottom: 6,
                    }}
                  >
                    <span className="badge badge-info">{conv.platform.toUpperCase()}</span>
                    {draft && (
                      <span
                        className={`badge ${
                          draft.status === 'approved'
                            ? 'badge-success'
                            : draft.status === 'dismissed'
                            ? 'badge-danger'
                            : 'badge-warning'
                        }`}
                      >
                        {draft.status}
                      </span>
                    )}
                  </div>
                  <div style={{ fontSize: 13.5, fontWeight: 600, marginBottom: 4 }}>
                    {conv.title || conv.content.slice(0, 72)}
                  </div>
                  <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
                    {conv.author_name || conv.author_handle || 'Unknown author'}
                  </div>
                </button>
              )
            })}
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
                    {typeof selected.relevance_score === 'number' && (
                      <span className="badge badge-success">
                        Relevance:{' '}
                        {Math.round(
                          selected.relevance_score * (selected.relevance_score <= 1 ? 100 : 1)
                        )}
                        %
                      </span>
                    )}
                  </div>
                  <h3 style={{ margin: 0, fontSize: 17 }}>
                    {selected.title || 'Captured Post'}
                  </h3>
                  <div style={{ fontSize: 12.5, color: 'var(--text-secondary)', marginTop: 4 }}>
                    By {selected.author_name || 'Unknown'}{' '}
                    {selected.author_handle ? `(${selected.author_handle})` : ''}
                  </div>
                </div>

                <div style={{ display: 'flex', gap: 8 }}>
                  <button
                    className="btn btn-sm"
                    onClick={handleResearchContext}
                    disabled={researching}
                  >
                    {researching ? <Loader2 size={13} className="spin" /> : <Search size={13} />}
                    {researching ? 'Researching...' : 'Research Context'}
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
                    borderRadius: 10,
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
                    borderRadius: 10,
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
                  borderRadius: 10,
                  background: 'var(--bg-surface-elevated)',
                  fontSize: 13.5,
                  whiteSpace: 'pre-wrap',
                  maxHeight: 200,
                  overflowY: 'auto',
                }}
              >
                {selected.content}
              </div>

              <div style={{ borderTop: '1px solid var(--border-subtle)', paddingTop: 14 }}>
                <div
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    marginBottom: 8,
                  }}
                >
                  <label className="field-label" style={{ margin: 0 }}>
                    Drafted Reply {activeDraft ? `(${activeDraft.status})` : ''}
                  </label>
                  <button
                    className="btn btn-sm"
                    onClick={handleGenerateDraft}
                    disabled={working}
                  >
                    {working ? <Loader2 size={13} className="spin" /> : <Sparkles size={13} />}
                    {activeDraft ? 'Regenerate Draft' : 'Generate Draft'}
                  </button>
                </div>

                <textarea
                  className="textarea"
                  rows={5}
                  value={draftText}
                  onChange={(e) => setDraftText(e.target.value)}
                  placeholder="No draft yet. Click 'Generate Draft' to craft an authentic reply."
                />

                {activeDraft && (
                  <div style={{ marginTop: 10 }}>
                    <input
                      className="input"
                      placeholder="Optional feedback note for AI memory (e.g. 'too formal', 'great technical angle')..."
                      value={feedbackNote}
                      onChange={(e) => setFeedbackNote(e.target.value)}
                    />
                  </div>
                )}

                <div
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    gap: 8,
                    marginTop: 12,
                    flexWrap: 'wrap',
                  }}
                >
                  <div style={{ display: 'flex', gap: 8 }}>
                    <button className="btn btn-sm" onClick={handleCopy} disabled={!draftText.trim()}>
                      {copied ? <Check size={14} /> : <Copy size={14} />}
                      {copied ? 'Copied' : 'Copy'}
                    </button>
                    {activeDraft && (
                      <button
                        className="btn btn-sm"
                        onClick={() => handleUpdateDraft()}
                        disabled={working}
                      >
                        Save Edits
                      </button>
                    )}
                  </div>

                  {activeDraft && (
                    <div style={{ display: 'flex', gap: 8 }}>
                      <button
                        className="btn btn-danger btn-sm"
                        onClick={() => handleUpdateDraft('dismissed')}
                        disabled={working}
                      >
                        <Trash2 size={14} />
                        Dismiss
                      </button>
                      <button
                        className="btn btn-success btn-sm"
                        onClick={() => handleUpdateDraft('approved')}
                        disabled={working}
                      >
                        <Check size={14} />
                        Approve & Log
                      </button>
                    </div>
                  )}
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
