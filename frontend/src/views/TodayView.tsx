import { useEffect, useState, type FormEvent } from 'react'
import {
  Check,
  CheckCircle2,
  Copy,
  Loader2,
  Radar,
  Send,
  Sparkles,
  Trash2,
  Wand2,
} from 'lucide-react'
import { api } from '../api/client'
import type {
  BriefingData,
  Conversation,
  Draft,
  NavView,
  Profile,
  ReplyTone,
} from '../types'

interface TodayViewProps {
  onNavigate: (view: NavView) => void
  onOpenIntake: () => void
  onToast: (msg: string, type?: 'success' | 'error') => void
  refreshToken: number
}

const TONES: { id: ReplyTone; label: string }[] = [
  { id: 'technical', label: 'Technical' },
  { id: 'conversational', label: 'Conversational' },
  { id: 'punchy', label: 'Punchy' },
  { id: 'question', label: 'Question' },
]

export function TodayView({
  onNavigate,
  onOpenIntake,
  onToast,
  refreshToken,
}: TodayViewProps) {
  const [briefing, setBriefing] = useState<BriefingData | null>(null)
  const [profile, setProfile] = useState<Profile | null>(null)
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [pendingDrafts, setPendingDrafts] = useState<Draft[]>([])
  const [draftEdits, setDraftEdits] = useState<Record<number, string>>({})
  const [feedbackNotes, setFeedbackNotes] = useState<Record<number, string>>({})
  const [loading, setLoading] = useState(true)
  const [workingDraftId, setWorkingDraftId] = useState<number | null>(null)
  const [copiedId, setCopiedId] = useState<number | null>(null)

  // Inline quick capture
  const [quickPlatform, setQuickPlatform] = useState<'linkedin' | 'x' | 'reddit'>('linkedin')
  const [quickInput, setQuickInput] = useState('')
  const [capturing, setCapturing] = useState(false)

  const loadData = async () => {
    setLoading(true)
    try {
      const [b, p, convs, drafts] = await Promise.all([
        api.getBriefing(),
        api.getProfile().catch(() => null),
        api.getConversations(),
        api.getDrafts('pending'),
      ])
      setBriefing(b)
      setProfile(p)
      setConversations(convs)
      setPendingDrafts(drafts)
      const edits: Record<number, string> = {}
      for (const d of drafts) edits[d.id] = d.content
      setDraftEdits(edits)
    } catch (err) {
      onToast(err instanceof Error ? err.message : 'Unable to load Today queue', 'error')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadData()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [refreshToken])

  const convById = new Map(conversations.map((c) => [c.id, c]))

  const hasProfile = Boolean(profile?.background?.trim() || profile?.skills?.length)
  const hasConversations = conversations.length > 0
  const hasApproved = (briefing?.stats?.approved_drafts ?? 0) > 0

  const handleQuickCapture = async (e: FormEvent) => {
    e.preventDefault()
    const raw = quickInput.trim()
    if (!raw) return
    setCapturing(true)
    try {
      const isUrl = /^https?:\/\//i.test(raw)
      await api.captureManual({
        platform: quickPlatform,
        url: isUrl ? raw : undefined,
        content: isUrl ? `Captured URL: ${raw}` : raw,
      })
      setQuickInput('')
      onToast('Captured post & drafted reply', 'success')
      await loadData()
    } catch (err) {
      onToast(err instanceof Error ? err.message : 'Quick capture failed', 'error')
    } finally {
      setCapturing(false)
    }
  }

  const handleRegenerateTone = async (draft: Draft, tone: ReplyTone) => {
    setWorkingDraftId(draft.id)
    try {
      const updated = await api.generateConversationDraft(draft.conversation_id, tone)
      setPendingDrafts((prev) => prev.map((d) => (d.id === draft.id ? updated : d)))
      setDraftEdits((prev) => ({ ...prev, [updated.id]: updated.content, [draft.id]: updated.content }))
      onToast(`Rewrote reply in ${tone} tone`, 'success')
      if (updated.id !== draft.id) await loadData()
    } catch (err) {
      onToast(err instanceof Error ? err.message : 'Failed to regenerate tone', 'error')
    } finally {
      setWorkingDraftId(null)
    }
  }

  const handleDraftAction = async (draft: Draft, status: 'approved' | 'dismissed') => {
    setWorkingDraftId(draft.id)
    const editedContent = draftEdits[draft.id] ?? draft.content
    const wasEdited = editedContent.trim() !== draft.content.trim()
    const note = feedbackNotes[draft.id]?.trim()
    try {
      await api.updateDraft(draft.id, {
        status,
        content: editedContent,
        was_edited: wasEdited,
        ...(note ? { feedback_note: note } : {}),
      })
      setPendingDrafts((prev) => prev.filter((d) => d.id !== draft.id))
      onToast(
        status === 'approved' ? 'Approved & logged to style memory' : 'Dismissed draft',
        'success'
      )
    } catch (err) {
      onToast(err instanceof Error ? err.message : 'Failed to update draft', 'error')
    } finally {
      setWorkingDraftId(null)
    }
  }

  const handleCopy = async (draft: Draft) => {
    const text = draftEdits[draft.id] ?? draft.content
    await navigator.clipboard.writeText(text)
    setCopiedId(draft.id)
    onToast('Copied reply to clipboard', 'success')
    setTimeout(() => setCopiedId(null), 1600)
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      {/* 3-Step Progress Strip */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
          gap: 12,
        }}
      >
        <button
          type="button"
          className="card list-item"
          onClick={onOpenIntake}
          style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 10 }}
        >
          <div>
            <div style={{ fontSize: 11.5, color: 'var(--text-muted)', fontWeight: 600 }}>
              STEP 1
            </div>
            <div style={{ fontSize: 14, fontWeight: 600 }}>Tell pagent about you</div>
          </div>
          {hasProfile ? (
            <CheckCircle2 size={18} color="var(--success)" />
          ) : (
            <Wand2 size={17} color="var(--text-secondary)" />
          )}
        </button>

        <button
          type="button"
          className="card list-item"
          onClick={() => onNavigate('radar')}
          style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 10 }}
        >
          <div>
            <div style={{ fontSize: 11.5, color: 'var(--text-muted)', fontWeight: 600 }}>
              STEP 2
            </div>
            <div style={{ fontSize: 14, fontWeight: 600 }}>Scan &amp; Find Opportunities</div>
          </div>
          {hasConversations ? (
            <CheckCircle2 size={18} color="var(--success)" />
          ) : (
            <Radar size={17} color="var(--text-secondary)" />
          )}
        </button>

        <button
          type="button"
          className="card list-item"
          onClick={() => onNavigate('studio')}
          style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 10 }}
        >
          <div>
            <div style={{ fontSize: 11.5, color: 'var(--text-muted)', fontWeight: 600 }}>
              STEP 3
            </div>
            <div style={{ fontSize: 14, fontWeight: 600 }}>Review &amp; Post</div>
          </div>
          {hasApproved ? (
            <CheckCircle2 size={18} color="var(--success)" />
          ) : (
            <Send size={17} color="var(--text-secondary)" />
          )}
        </button>
      </div>

      {/* Inline Quick-Capture Bar */}
      <form
        onSubmit={handleQuickCapture}
        className="card"
        style={{ display: 'flex', flexDirection: 'column', gap: 10 }}
      >
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: 10,
            flexWrap: 'wrap',
          }}
        >
          <span style={{ fontSize: 13.5, fontWeight: 600 }}>
            Quick Capture — Paste any LinkedIn, X, or Reddit post/URL
          </span>
          <div className="pill-bar">
            {(['linkedin', 'x', 'reddit'] as const).map((p) => (
              <button
                type="button"
                key={p}
                className={`pill ${quickPlatform === p ? 'active' : ''}`}
                style={{ padding: '4px 10px', fontSize: 12 }}
                onClick={() => setQuickPlatform(p)}
              >
                {p === 'linkedin' ? 'LinkedIn' : p === 'x' ? 'X' : 'Reddit'}
              </button>
            ))}
          </div>
        </div>

        <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
          <input
            className="input"
            style={{ flex: 1, minWidth: 240 }}
            value={quickInput}
            onChange={(e) => setQuickInput(e.target.value)}
            placeholder="Paste a post text or URL to get an instant reply draft..."
          />
          <button
            type="submit"
            className="btn btn-primary"
            disabled={capturing || !quickInput.trim()}
          >
            {capturing ? <Loader2 size={15} className="spin" /> : <Sparkles size={15} />}
            {capturing ? 'Drafting...' : 'Draft Reply'}
          </button>
        </div>
      </form>

      {/* Stats Row */}
      <div className="grid-stats" style={{ marginBottom: 0 }}>
        <div className="card stat-card">
          <div className="stat-label">Ready to Post</div>
          <div className="stat-value">{pendingDrafts.length}</div>
        </div>
        <div className="card stat-card">
          <div className="stat-label">Conversations</div>
          <div className="stat-value">
            {Number(briefing?.stats?.total_conversations ?? conversations.length)}
          </div>
        </div>
        <div className="card stat-card">
          <div className="stat-label">People Discovered</div>
          <div className="stat-value">{Number(briefing?.stats?.total_people ?? 0)}</div>
        </div>
        <div className="card stat-card">
          <div className="stat-label">Approved Replies</div>
          <div className="stat-value">{Number(briefing?.stats?.approved_drafts ?? 0)}</div>
        </div>
      </div>

      {/* Ready-to-Post Queue */}
      <div className="card">
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            marginBottom: 14,
          }}
        >
          <div>
            <h3 style={{ margin: 0, fontSize: 16 }}>Ready-to-Post Queue</h3>
            <p style={{ margin: '2px 0 0', fontSize: 12.5, color: 'var(--text-secondary)' }}>
              Switch tone, tweak text, copy, and approve.
            </p>
          </div>
          <button className="btn btn-sm" onClick={() => onNavigate('radar')}>
            Open Radar
          </button>
        </div>

        {loading ? (
          <div style={{ padding: 30, textAlign: 'center', color: 'var(--text-secondary)' }}>
            <Loader2 size={18} className="spin" />
          </div>
        ) : pendingDrafts.length === 0 ? (
          <div className="empty-state" style={{ padding: '32px 16px' }}>
            <h3>Your queue is clear</h3>
            <p>
              Paste a post above or scan Reddit, HN, GitHub, and RSS in Radar to queue fresh
              replies.
            </p>
            <button className="btn btn-primary btn-sm" onClick={() => onNavigate('radar')}>
              Find Conversations in Radar
            </button>
          </div>
        ) : (
          <div className="list-stack" style={{ gap: 14 }}>
            {pendingDrafts.map((draft) => {
              const conv = convById.get(draft.conversation_id)
              const busy = workingDraftId === draft.id
              return (
                <div
                  key={draft.id}
                  style={{
                    padding: 16,
                    borderRadius: 10,
                    background: 'var(--bg-surface-elevated)',
                    border: '1px solid var(--border-subtle)',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: 10,
                  }}
                >
                  <div
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      gap: 10,
                      flexWrap: 'wrap',
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8, minWidth: 0 }}>
                      <span className="badge badge-info">
                        {(conv?.platform || 'post').toUpperCase()}
                      </span>
                      <strong
                        style={{
                          fontSize: 13.5,
                          overflow: 'hidden',
                          textOverflow: 'ellipsis',
                          whiteSpace: 'nowrap',
                        }}
                      >
                        {conv?.title || conv?.content?.slice(0, 72) || `Conversation #${draft.conversation_id}`}
                      </strong>
                    </div>

                    <div className="pill-bar">
                      {TONES.map((t) => (
                        <button
                          key={t.id}
                          type="button"
                          disabled={busy}
                          className={`pill ${draft.tone === t.id ? 'active' : ''}`}
                          style={{ padding: '3px 9px', fontSize: 11.5 }}
                          onClick={() => handleRegenerateTone(draft, t.id)}
                        >
                          {t.label}
                        </button>
                      ))}
                    </div>
                  </div>

                  {conv?.relevance_reason && (
                    <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
                      {conv.relevance_reason}
                    </div>
                  )}

                  <textarea
                    className="textarea"
                    rows={3}
                    value={draftEdits[draft.id] ?? draft.content}
                    onChange={(e) =>
                      setDraftEdits((prev) => ({ ...prev, [draft.id]: e.target.value }))
                    }
                  />

                  <div
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      gap: 10,
                      flexWrap: 'wrap',
                    }}
                  >
                    <input
                      className="input"
                      style={{ flex: 1, minWidth: 200, padding: '6px 10px', fontSize: 12.5 }}
                      placeholder="Optional note for style memory..."
                      value={feedbackNotes[draft.id] || ''}
                      onChange={(e) =>
                        setFeedbackNotes((prev) => ({ ...prev, [draft.id]: e.target.value }))
                      }
                    />
                    <div style={{ display: 'flex', gap: 8 }}>
                      <button
                        type="button"
                        className="btn btn-sm"
                        onClick={() => handleCopy(draft)}
                      >
                        {copiedId === draft.id ? <Check size={13} /> : <Copy size={13} />}
                        {copiedId === draft.id ? 'Copied' : 'Copy'}
                      </button>
                      <button
                        type="button"
                        className="btn btn-danger btn-sm"
                        disabled={busy}
                        onClick={() => handleDraftAction(draft, 'dismissed')}
                      >
                        <Trash2 size={13} />
                        Dismiss
                      </button>
                      <button
                        type="button"
                        className="btn btn-success btn-sm"
                        disabled={busy}
                        onClick={() => handleDraftAction(draft, 'approved')}
                      >
                        <Check size={13} />
                        Approve
                      </button>
                    </div>
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </div>
    </div>
  )
}
