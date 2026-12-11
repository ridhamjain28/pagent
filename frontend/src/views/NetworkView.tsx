import { useEffect, useState, type FormEvent } from 'react'
import {
  Check,
  Copy,
  Loader2,
  MessageSquarePlus,
  Search,
  Sparkles,
  Users,
} from 'lucide-react'
import { api } from '../api/client'
import { asList, type Person, type RelationshipStage } from '../types'

interface NetworkViewProps {
  onToast: (msg: string, type?: 'success' | 'error') => void
  refreshToken: number
}

const STAGES: RelationshipStage[] = ['discovered', 'engaged', 'connected', 'collaborating']

export function NetworkView({ onToast, refreshToken }: NetworkViewProps) {
  const [people, setPeople] = useState<Person[]>([])
  const [stageFilter, setStageFilter] = useState<string>('all')
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [loading, setLoading] = useState(true)
  const [working, setWorking] = useState(false)
  const [researching, setResearching] = useState(false)
  const [followupNote, setFollowupNote] = useState('')
  const [interactionSummary, setInteractionSummary] = useState('')
  const [copied, setCopied] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const loadPeople = async () => {
    setLoading(true)
    setError(null)
    try {
      const list = await api.getPeople()
      setPeople(list)
      if (list.length > 0 && !list.some((p) => p.id === selectedId)) {
        setSelectedId(list[0].id)
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load Network')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadPeople()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [refreshToken])

  const filtered =
    stageFilter === 'all' ? people : people.filter((p) => p.stage === stageFilter)
  const selected = filtered.find((p) => p.id === selectedId) || filtered[0] || null

  const handleStageChange = async (person: Person, stage: RelationshipStage) => {
    setWorking(true)
    try {
      const updated = await api.updatePerson(person.id, { stage })
      setPeople((prev) => prev.map((p) => (p.id === person.id ? { ...p, ...updated, stage } : p)))
      onToast(`Moved ${person.name} to ${stage}`, 'success')
    } catch (err) {
      onToast(err instanceof Error ? err.message : 'Failed to update stage', 'error')
    } finally {
      setWorking(false)
    }
  }

  const handleResearchPerson = async (person: Person) => {
    setResearching(true)
    try {
      const updated = await api.researchPerson(person.id)
      setPeople((prev) => prev.map((p) => (p.id === person.id ? { ...p, ...updated } : p)))
      onToast(`Background research complete for ${person.name}`, 'success')
    } catch (err) {
      onToast(err instanceof Error ? err.message : 'Failed to research person', 'error')
    } finally {
      setResearching(false)
    }
  }

  const handleDraftFollowup = async (person: Person) => {
    setWorking(true)
    setFollowupNote('')
    try {
      const res = await api.generateFollowup(person.id)
      const text = res.note || res.content || res.message || res.draft?.content || ''
      setFollowupNote(text)
      onToast('Drafted connection note', 'success')
    } catch (err) {
      onToast(err instanceof Error ? err.message : 'Failed to draft note', 'error')
    } finally {
      setWorking(false)
    }
  }

  const handleLogInteraction = async (e: FormEvent) => {
    e.preventDefault()
    if (!selected || !interactionSummary.trim()) return
    setWorking(true)
    try {
      const created = await api.addPersonInteraction(selected.id, {
        kind: 'note',
        platform: selected.platform || 'manual',
        summary: interactionSummary.trim(),
      })
      setPeople((prev) =>
        prev.map((p) =>
          p.id === selected.id
            ? { ...p, interactions: [created, ...(p.interactions || [])] }
            : p
        )
      )
      setInteractionSummary('')
      onToast('Interaction logged', 'success')
    } catch (err) {
      onToast(err instanceof Error ? err.message : 'Failed to log interaction', 'error')
    } finally {
      setWorking(false)
    }
  }

  const handleCopyFollowup = async () => {
    if (!followupNote.trim()) return
    await navigator.clipboard.writeText(followupNote)
    setCopied(true)
    setTimeout(() => setCopied(false), 1600)
  }

  const sharedInterests = selected ? asList(selected.shared_interests) : []

  return (
    <div>
      <div className="pill-bar" style={{ marginBottom: 18 }}>
        <button
          className={`pill ${stageFilter === 'all' ? 'active' : ''}`}
          onClick={() => setStageFilter('all')}
        >
          All ({people.length})
        </button>
        {STAGES.map((s) => (
          <button
            key={s}
            className={`pill ${stageFilter === s ? 'active' : ''}`}
            onClick={() => setStageFilter(s)}
          >
            {s.charAt(0).toUpperCase() + s.slice(1)} (
            {people.filter((p) => p.stage === s).length})
          </button>
        ))}
      </div>

      {error && <div className="error-banner">{error}</div>}

      {loading ? (
        <div className="card" style={{ padding: 40, textAlign: 'center', color: 'var(--text-secondary)' }}>
          <Loader2 size={20} className="spin" />
        </div>
      ) : filtered.length === 0 ? (
        <div className="empty-state">
          <Users size={28} />
          <h3>No people in this stage</h3>
          <p>Run agents in Radar or capture a LinkedIn / X post to discover relevant peers.</p>
        </div>
      ) : (
        <div className="split-pane">
          <div className="list-stack" style={{ maxHeight: '72vh', overflowY: 'auto', paddingRight: 4 }}>
            {filtered.map((person) => (
              <button
                key={person.id}
                className={`list-item ${selected?.id === person.id ? 'selected' : ''}`}
                onClick={() => {
                  setSelectedId(person.id)
                  setFollowupNote('')
                }}
              >
                <div
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    gap: 6,
                    marginBottom: 4,
                  }}
                >
                  <span style={{ fontWeight: 600, fontSize: 14 }}>{person.name}</span>
                  <span className="badge badge-accent">{person.stage}</span>
                </div>
                <div style={{ fontSize: 12, color: 'var(--text-secondary)', display: 'flex', gap: 6 }}>
                  {person.platform && (
                    <span className="badge badge-info">{person.platform.toUpperCase()}</span>
                  )}
                  <span>{person.handle || 'Discovered contact'}</span>
                </div>
              </button>
            ))}
          </div>

          {selected && (
            <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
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
                  <h3 style={{ margin: 0, fontSize: 18 }}>{selected.name}</h3>
                  <div style={{ fontSize: 13, color: 'var(--text-secondary)', marginTop: 3 }}>
                    {[selected.handle, selected.platform, selected.role, selected.company]
                      .filter(Boolean)
                      .join(' · ')}
                  </div>
                </div>

                <div style={{ minWidth: 170 }}>
                  <label className="field-label" style={{ marginBottom: 4 }}>
                    Relationship Stage
                  </label>
                  <select
                    className="select"
                    value={selected.stage}
                    disabled={working}
                    onChange={(e) =>
                      handleStageChange(selected, e.target.value as RelationshipStage)
                    }
                  >
                    {STAGES.map((s) => (
                      <option key={s} value={s}>
                        {s.charAt(0).toUpperCase() + s.slice(1)}
                      </option>
                    ))}
                  </select>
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
                  <strong>Why They Matter:</strong> {selected.relevance_reason}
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
                  <strong>Background Brief:</strong> {selected.context_brief}
                </div>
              )}

              {sharedInterests.length > 0 && (
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, alignItems: 'center' }}>
                  <span style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
                    Shared interests:
                  </span>
                  {sharedInterests.map((interest, idx) => (
                    <span key={idx} className="badge badge-success">
                      {interest}
                    </span>
                  ))}
                </div>
              )}

              <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
                <button
                  type="button"
                  className="btn"
                  onClick={() => handleResearchPerson(selected)}
                  disabled={researching}
                >
                  {researching ? <Loader2 size={15} className="spin" /> : <Search size={15} />}
                  {researching ? 'Researching...' : 'Research Background'}
                </button>
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={() => handleDraftFollowup(selected)}
                  disabled={working}
                >
                  {working ? <Loader2 size={15} className="spin" /> : <Sparkles size={15} />}
                  Draft Connection Note / Follow-up
                </button>
              </div>

              {followupNote && (
                <div
                  className="card"
                  style={{
                    background: 'var(--bg-surface-elevated)',
                    borderColor: 'var(--border-strong)',
                  }}
                >
                  <div
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      marginBottom: 8,
                    }}
                  >
                    <span className="badge badge-accent">Suggested Note</span>
                    <button type="button" className="btn btn-sm" onClick={handleCopyFollowup}>
                      {copied ? <Check size={13} /> : <Copy size={13} />}
                      {copied ? 'Copied' : 'Copy'}
                    </button>
                  </div>
                  <p style={{ margin: 0, fontSize: 13.5, whiteSpace: 'pre-wrap' }}>
                    {followupNote}
                  </p>
                </div>
              )}

              <div style={{ borderTop: '1px solid var(--border-subtle)', paddingTop: 14 }}>
                <h4 style={{ margin: '0 0 10px', fontSize: 14 }}>Interaction History</h4>

                <form
                  onSubmit={handleLogInteraction}
                  style={{ display: 'flex', gap: 8, marginBottom: 12 }}
                >
                  <input
                    className="input"
                    placeholder="Log a DM, comment, call, or meeting note..."
                    value={interactionSummary}
                    onChange={(e) => setInteractionSummary(e.target.value)}
                  />
                  <button
                    type="submit"
                    className="btn"
                    disabled={working || !interactionSummary.trim()}
                  >
                    <MessageSquarePlus size={15} />
                    Log
                  </button>
                </form>

                {!selected.interactions || selected.interactions.length === 0 ? (
                  <p style={{ margin: 0, fontSize: 13, color: 'var(--text-muted)' }}>
                    No interactions logged yet.
                  </p>
                ) : (
                  <div className="list-stack">
                    {selected.interactions.map((item) => (
                      <div
                        key={item.id}
                        style={{
                          padding: '10px 12px',
                          borderRadius: 8,
                          background: 'var(--bg-surface-elevated)',
                          fontSize: 13,
                        }}
                      >
                        <div style={{ display: 'flex', gap: 8, marginBottom: 4 }}>
                          {item.platform && <span className="badge">{item.platform}</span>}
                          {item.kind && <span className="badge badge-info">{item.kind}</span>}
                          {item.created_at && (
                            <span style={{ fontSize: 11.5, color: 'var(--text-muted)', marginLeft: 'auto' }}>
                              {new Date(item.created_at).toLocaleString()}
                            </span>
                          )}
                        </div>
                        <div>{item.summary}</div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
