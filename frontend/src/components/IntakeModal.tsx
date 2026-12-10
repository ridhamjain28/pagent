import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Check, Loader2, Sparkles, X } from 'lucide-react'
import { api } from '../api/client'
import type { Profile } from '../types'

interface IntakeModalProps {
  open: boolean
  onClose: () => void
  onSaved: (profile: Profile) => void
  onToast: (msg: string, type?: 'success' | 'error') => void
}

export function IntakeModal({ open, onClose, onSaved, onToast }: IntakeModalProps) {
  const dialogRef = useRef<HTMLDialogElement>(null)
  const [rawText, setRawText] = useState('')
  const [extracting, setExtracting] = useState(false)
  const [saving, setSaving] = useState(false)
  const [parsed, setParsed] = useState<Profile | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const dialog = dialogRef.current
    if (!dialog) return
    if (open && !dialog.open) {
      dialog.showModal()
    } else if (!open && dialog.open) {
      dialog.close()
    }
  }, [open])

  const handleExtract = async (e: FormEvent) => {
    e.preventDefault()
    if (!rawText.trim()) {
      setError('Paste your bio, resume, project notes, or a quick brain dump first.')
      return
    }
    setExtracting(true)
    setError(null)
    try {
      const result = await api.parseProfile(rawText.trim())
      setParsed(result)
      onToast('Domain Intelligence Agent extracted your profile', 'success')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to extract profile')
    } finally {
      setExtracting(false)
    }
  }

  const handleSave = async () => {
    if (!parsed) return
    setSaving(true)
    setError(null)
    try {
      const saved = await api.updateProfile(parsed)
      onToast('Profile & sources saved', 'success')
      onSaved(saved)
      onClose()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save profile')
    } finally {
      setSaving(false)
    }
  }

  return (
    <dialog
      ref={dialogRef}
      className="modal-dialog wide"
      aria-labelledby="intake-dialog-title"
      onCancel={(e) => {
        e.preventDefault()
        onClose()
      }}
      onClick={(e) => {
        if (e.target === dialogRef.current) onClose()
      }}
    >
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          marginBottom: 14,
        }}
      >
        <div>
          <h3 id="intake-dialog-title" style={{ margin: 0, fontSize: 17 }}>
            Tell pagent About You
          </h3>
          <p style={{ margin: '3px 0 0', fontSize: 12.5, color: 'var(--text-secondary)' }}>
            Paste a bio, resume, or just what you are into. Your AI helper will extract your
            skills, projects, voice style, and discovery sources.
          </p>
        </div>
        <button type="button" className="btn btn-ghost btn-sm" onClick={onClose} aria-label="Close">
          <X size={18} />
        </button>
      </div>

      {error && <div className="error-banner">{error}</div>}

      <form onSubmit={handleExtract} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        <textarea
          className="textarea"
          rows={5}
          autoFocus
          value={rawText}
          onChange={(e) => setRawText(e.target.value)}
          placeholder="Example: I'm a backend/AI engineer building local-first agent workflows with Python, FastAPI, and Ollama. I care about evals, developer tools, and open-source LLM tooling..."
        />
        <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8 }}>
          <button type="button" className="btn" onClick={onClose}>
            Cancel
          </button>
          <button type="submit" className="btn btn-primary" disabled={extracting}>
            {extracting ? <Loader2 size={15} className="spin" /> : <Sparkles size={15} />}
            {extracting ? 'Extracting with AI Agents...' : 'Extract with AI Agents'}
          </button>
        </div>
      </form>

      {parsed && (
        <div
          className="card"
          style={{
            marginTop: 18,
            background: 'var(--bg-surface-elevated)',
            borderColor: 'var(--border-strong)',
            display: 'flex',
            flexDirection: 'column',
            gap: 10,
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <span className="badge badge-accent">Extracted Profile Preview</span>
            <button
              type="button"
              className="btn btn-success btn-sm"
              onClick={handleSave}
              disabled={saving}
            >
              {saving ? <Loader2 size={14} className="spin" /> : <Check size={14} />}
              {saving ? 'Saving...' : 'Save to Profile'}
            </button>
          </div>

          <div style={{ fontSize: 13.5 }}>
            <strong>{parsed.name || 'Unnamed'}</strong>
            {parsed.headline ? ` — ${parsed.headline}` : ''}
          </div>
          {parsed.background && (
            <div style={{ fontSize: 12.5, color: 'var(--text-secondary)' }}>{parsed.background}</div>
          )}
          {parsed.voice_style && (
            <div style={{ fontSize: 12.5 }}>
              <strong>Voice:</strong> {parsed.voice_style}
            </div>
          )}
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
            {(parsed.skills || []).map((s, i) => (
              <span key={`sk-${i}`} className="badge badge-info">
                {s}
              </span>
            ))}
            {(parsed.interests || []).map((s, i) => (
              <span key={`in-${i}`} className="badge">
                {s}
              </span>
            ))}
          </div>
          {(parsed.projects || []).length > 0 && (
            <div style={{ fontSize: 12.5 }}>
              <strong>Projects:</strong> {parsed.projects.join(' · ')}
            </div>
          )}
          <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
            <strong>Sources:</strong>{' '}
            {[
              parsed.subreddits?.length ? `r/${parsed.subreddits.join(', r/')}` : '',
              parsed.hn_queries?.length ? `HN: ${parsed.hn_queries.join(', ')}` : '',
              parsed.github_queries?.length ? `GitHub: ${parsed.github_queries.join(', ')}` : '',
              parsed.rss_feeds?.length ? `${parsed.rss_feeds.length} RSS feeds` : '',
            ]
              .filter(Boolean)
              .join(' | ') || 'Default sources'}
          </div>
        </div>
      )}
    </dialog>
  )
}
