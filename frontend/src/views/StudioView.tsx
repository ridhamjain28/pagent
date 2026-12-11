import { useEffect, useState } from 'react'
import { Check, Copy, Loader2, PenTool, Save, Sparkles } from 'lucide-react'
import { api } from '../api/client'
import { asList, type BrandingIdea } from '../types'

interface StudioViewProps {
  onToast: (msg: string, type?: 'success' | 'error') => void
  refreshToken: number
}

const CHAR_LIMITS: Record<string, number> = {
  x: 280,
  linkedin: 3000,
  discussion: 4000,
}

export function StudioView({ onToast, refreshToken }: StudioViewProps) {
  const [ideas, setIdeas] = useState<BrandingIdea[]>([])
  const [filter, setFilter] = useState<'all' | 'linkedin' | 'x' | 'discussion'>('all')
  const [edits, setEdits] = useState<Record<number, { title: string; content: string }>>({})
  const [copiedId, setCopiedId] = useState<number | null>(null)
  const [savingId, setSavingId] = useState<number | null>(null)
  const [loading, setLoading] = useState(true)
  const [generating, setGenerating] = useState(false)

  const loadIdeas = async () => {
    setLoading(true)
    try {
      const data = await api.getBrandingIdeas()
      setIdeas(data)
      const map: Record<number, { title: string; content: string }> = {}
      for (const idea of data) {
        map[idea.id] = { title: idea.title || idea.hook || '', content: idea.content || '' }
      }
      setEdits(map)
    } catch (err) {
      onToast(err instanceof Error ? err.message : 'Failed to load Studio', 'error')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadIdeas()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [refreshToken])

  const handleGenerate = async () => {
    setGenerating(true)
    try {
      const created = await api.generateBrandingIdeas()
      if (created.length > 0) {
        await loadIdeas()
      }
      onToast('Generated posts grounded in your projects & trends', 'success')
    } catch (err) {
      onToast(err instanceof Error ? err.message : 'Failed to generate ideas', 'error')
    } finally {
      setGenerating(false)
    }
  }

  const handleSave = async (idea: BrandingIdea, status?: string) => {
    setSavingId(idea.id)
    const current = edits[idea.id] || { title: idea.title || '', content: idea.content }
    try {
      const updated = await api.updateBrandingIdea(idea.id, {
        title: current.title,
        content: current.content,
        ...(status ? { status } : {}),
      })
      setIdeas((prev) => prev.map((i) => (i.id === idea.id ? { ...i, ...updated } : i)))
      onToast(status ? `Marked as ${status}` : 'Saved changes', 'success')
    } catch (err) {
      onToast(err instanceof Error ? err.message : 'Failed to save post', 'error')
    } finally {
      setSavingId(null)
    }
  }

  const handleCopy = async (idea: BrandingIdea) => {
    const content = edits[idea.id]?.content ?? idea.content
    await navigator.clipboard.writeText(content)
    setCopiedId(idea.id)
    onToast('Copied to clipboard', 'success')
    setTimeout(() => setCopiedId(null), 1600)
  }

  const visible =
    filter === 'all'
      ? ideas
      : ideas.filter((i) => (i.platform || '').toLowerCase().includes(filter))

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
          {(
            [
              { id: 'all', label: 'All' },
              { id: 'linkedin', label: 'LinkedIn Posts' },
              { id: 'x', label: 'X Threads' },
              { id: 'discussion', label: 'Tech Discussions' },
            ] as const
          ).map((p) => (
            <button
              key={p.id}
              className={`pill ${filter === p.id ? 'active' : ''}`}
              onClick={() => setFilter(p.id)}
            >
              {p.label}
            </button>
          ))}
        </div>

        <button className="btn btn-primary" onClick={handleGenerate} disabled={generating}>
          {generating ? <Loader2 size={15} className="spin" /> : <Sparkles size={15} />}
          {generating ? 'Generating...' : 'Generate from My Projects & Trends'}
        </button>
      </div>

      {loading ? (
        <div className="card" style={{ padding: 40, textAlign: 'center', color: 'var(--text-secondary)' }}>
          <Loader2 size={20} className="spin" />
        </div>
      ) : visible.length === 0 ? (
        <div className="empty-state">
          <PenTool size={28} />
          <h3>Studio is empty</h3>
          <p>Generate LinkedIn posts and X threads grounded in your projects and live trends.</p>
          <button className="btn btn-primary" onClick={handleGenerate} disabled={generating}>
            Generate from My Projects &amp; Trends
          </button>
        </div>
      ) : (
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(360px, 1fr))',
            gap: 16,
          }}
        >
          {visible.map((idea) => {
            const current = edits[idea.id] || {
              title: idea.title || idea.hook || '',
              content: idea.content || '',
            }
            const platKey = (idea.platform || 'linkedin').toLowerCase()
            const limit = platKey.includes('x')
              ? CHAR_LIMITS.x
              : platKey.includes('linkedin')
              ? CHAR_LIMITS.linkedin
              : CHAR_LIMITS.discussion
            const charCount = current.content.length
            const overLimit = charCount > limit
            const tags = asList(idea.grounded_in)

            return (
              <div
                key={idea.id}
                className="card"
                style={{ display: 'flex', flexDirection: 'column', gap: 10 }}
              >
                <div
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    gap: 8,
                  }}
                >
                  <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
                    <span className="badge badge-info">{(idea.platform || 'post').toUpperCase()}</span>
                    <span
                      className={`badge ${
                        idea.status === 'posted'
                          ? 'badge-success'
                          : idea.status === 'approved' || idea.status === 'ready'
                          ? 'badge-accent'
                          : ''
                      }`}
                    >
                      {idea.status || 'idea'}
                    </span>
                  </div>
                  <span
                    className="mono"
                    style={{
                      fontSize: 11.5,
                      color: overLimit ? 'var(--danger)' : 'var(--text-muted)',
                    }}
                  >
                    {charCount} / {limit}
                  </span>
                </div>

                <input
                  className="input"
                  style={{ fontWeight: 600 }}
                  value={current.title}
                  placeholder="Post title / hook..."
                  onChange={(e) =>
                    setEdits((prev) => ({
                      ...prev,
                      [idea.id]: { ...current, title: e.target.value },
                    }))
                  }
                />

                <textarea
                  className="textarea"
                  rows={6}
                  value={current.content}
                  onChange={(e) =>
                    setEdits((prev) => ({
                      ...prev,
                      [idea.id]: { ...current, content: e.target.value },
                    }))
                  }
                />

                {tags.length > 0 && (
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                    {tags.map((tag, idx) => (
                      <span key={idx} className="badge">
                        {tag}
                      </span>
                    ))}
                  </div>
                )}

                <div
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    gap: 8,
                    paddingTop: 4,
                    flexWrap: 'wrap',
                  }}
                >
                  <div style={{ display: 'flex', gap: 6 }}>
                    <button type="button" className="btn btn-sm" onClick={() => handleCopy(idea)}>
                      {copiedId === idea.id ? <Check size={13} /> : <Copy size={13} />}
                      {copiedId === idea.id ? 'Copied' : 'Copy'}
                    </button>
                    <button
                      type="button"
                      className="btn btn-sm"
                      disabled={savingId === idea.id}
                      onClick={() => handleSave(idea)}
                    >
                      <Save size={13} />
                      Save
                    </button>
                  </div>

                  <div style={{ display: 'flex', gap: 6 }}>
                    <button
                      type="button"
                      className="btn btn-sm"
                      disabled={savingId === idea.id}
                      onClick={() => handleSave(idea, 'approved')}
                    >
                      Ready
                    </button>
                    <button
                      type="button"
                      className="btn btn-success btn-sm"
                      disabled={savingId === idea.id}
                      onClick={() => handleSave(idea, 'posted')}
                    >
                      <Check size={13} />
                      Posted
                    </button>
                  </div>
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
