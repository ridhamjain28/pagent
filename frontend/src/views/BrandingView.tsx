import { useEffect, useState } from 'react'
import { Check, Copy, Loader2, Sparkles } from 'lucide-react'
import { api } from '../api/client'
import type { BrandingIdea } from '../types'

interface BrandingViewProps {
  onToast: (msg: string, type?: 'success' | 'error') => void
}

export function BrandingView({ onToast }: BrandingViewProps) {
  const [ideas, setIdeas] = useState<BrandingIdea[]>([])
  const [filter, setFilter] = useState<'all' | 'linkedin' | 'x' | 'discussion'>('all')
  const [approvedIds, setApprovedIds] = useState<Record<number, boolean>>({})
  const [copiedId, setCopiedId] = useState<number | null>(null)
  const [loading, setLoading] = useState(true)
  const [generating, setGenerating] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const loadIdeas = async () => {
    setLoading(true)
    setError(null)
    try {
      const data = await api.getBrandingIdeas()
      setIdeas(data)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load branding ideas')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadIdeas()
  }, [])

  const handleGenerate = async () => {
    setGenerating(true)
    try {
      const created = await api.generateBrandingIdeas()
      if (created.length > 0) {
        setIdeas((prev) => [...created, ...prev.filter((p) => !created.some((c) => c.id === p.id))])
      } else {
        await loadIdeas()
      }
      onToast('Generated LinkedIn, X, and technical discussion ideas', 'success')
    } catch (err) {
      onToast(err instanceof Error ? err.message : 'Failed to generate ideas', 'error')
    } finally {
      setGenerating(false)
    }
  }

  const handleCopy = async (idea: BrandingIdea) => {
    await navigator.clipboard.writeText(idea.content)
    setCopiedId(idea.id)
    onToast('Copied post to clipboard', 'success')
    setTimeout(() => setCopiedId(null), 1800)
  }

  const handleApprove = (idea: BrandingIdea) => {
    setApprovedIds((prev) => ({ ...prev, [idea.id]: true }))
    onToast('Marked idea as approved for publishing', 'success')
  }

  const visible =
    filter === 'all'
      ? ideas
      : ideas.filter((i) => i.platform.toLowerCase().includes(filter))

  return (
    <div>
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
          {(
            [
              { id: 'all', label: 'All Formats' },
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
          {generating ? 'Generating Ideas...' : 'Generate Ideas'}
        </button>
      </div>

      {error && <div className="error-banner">{error}</div>}

      {loading ? (
        <div className="card" style={{ padding: 40, textAlign: 'center', color: 'var(--text-secondary)' }}>
          <Loader2 size={20} className="spin" />
          <div style={{ marginTop: 8 }}>Loading personal branding ideas...</div>
        </div>
      ) : visible.length === 0 ? (
        <div className="empty-state">
          <Sparkles size={28} />
          <h3>No content ideas yet</h3>
          <p>
            Generate LinkedIn posts, X threads, and technical discussions grounded in your projects
            and live industry trends.
          </p>
          <button className="btn btn-primary" onClick={handleGenerate} disabled={generating}>
            Generate Ideas
          </button>
        </div>
      ) : (
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))',
            gap: 16,
          }}
        >
          {visible.map((idea) => {
            const isApproved = approvedIds[idea.id] || idea.status === 'approved'
            return (
              <div key={idea.id} className="card" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
                  <span className="badge badge-info">{idea.platform.toUpperCase()}</span>
                  {isApproved && <span className="badge badge-success">Approved</span>}
                </div>

                {(idea.title || idea.hook) && (
                  <h4 style={{ margin: 0, fontSize: 15 }}>{idea.title || idea.hook}</h4>
                )}

                <div
                  style={{
                    flex: 1,
                    padding: 12,
                    borderRadius: 10,
                    background: 'var(--bg-surface-elevated)',
                    fontSize: 13.5,
                    whiteSpace: 'pre-wrap',
                  }}
                >
                  {idea.content}
                </div>

                {idea.grounded_in && idea.grounded_in.length > 0 && (
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                    {idea.grounded_in.map((tag, i) => (
                      <span key={i} className="badge">
                        {tag}
                      </span>
                    ))}
                  </div>
                )}

                <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, paddingTop: 4 }}>
                  <button className="btn btn-sm" onClick={() => handleCopy(idea)}>
                    {copiedId === idea.id ? <Check size={14} /> : <Copy size={14} />}
                    {copiedId === idea.id ? 'Copied' : 'Copy'}
                  </button>
                  {!isApproved && (
                    <button
                      className="btn btn-success btn-sm"
                      onClick={() => handleApprove(idea)}
                    >
                      <Check size={14} />
                      Approve
                    </button>
                  )}
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
