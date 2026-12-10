import { useEffect, useRef, useState, type FormEvent } from 'react'
import { X, Sparkles, Copy, Check, Loader2 } from 'lucide-react'
import { api } from '../api/client'
import type { Draft } from '../types'

interface CaptureModalProps {
  open: boolean
  onClose: () => void
  onCaptured: (message: string) => void
}

export function CaptureModal({ open, onClose, onCaptured }: CaptureModalProps) {
  const dialogRef = useRef<HTMLDialogElement>(null)
  const [platform, setPlatform] = useState<'linkedin' | 'x'>('linkedin')
  const [url, setUrl] = useState('')
  const [authorName, setAuthorName] = useState('')
  const [authorHandle, setAuthorHandle] = useState('')
  const [title, setTitle] = useState('')
  const [content, setContent] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [generatedDraft, setGeneratedDraft] = useState<Draft | null>(null)
  const [copied, setCopied] = useState(false)

  useEffect(() => {
    const dialog = dialogRef.current
    if (!dialog) return
    if (open && !dialog.open) {
      dialog.showModal()
    } else if (!open && dialog.open) {
      dialog.close()
    }
  }, [open])

  const resetAndClose = () => {
    setError(null)
    setGeneratedDraft(null)
    setCopied(false)
    onClose()
  }

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault()
    if (!content.trim() && !url.trim()) {
      setError('Paste the post content or URL to capture.')
      return
    }
    setSubmitting(true)
    setError(null)
    try {
      const res = await api.captureManual({
        platform,
        url: url.trim() || undefined,
        author_name: authorName.trim() || undefined,
        author_handle: authorHandle.trim() || undefined,
        title: title.trim() || undefined,
        content: content.trim() || `Captured from ${url.trim()}`,
      })
      if (res.draft) {
        setGeneratedDraft(res.draft)
      }
      onCaptured('Post captured & reply drafted')
      if (!res.draft) {
        resetAndClose()
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to capture post')
    } finally {
      setSubmitting(false)
    }
  }

  const handleCopy = async () => {
    if (!generatedDraft?.content) return
    await navigator.clipboard.writeText(generatedDraft.content)
    setCopied(true)
    setTimeout(() => setCopied(false), 1800)
  }

  return (
    <dialog
      ref={dialogRef}
      className="modal-dialog"
      aria-labelledby="capture-dialog-title"
      onCancel={(e) => {
        e.preventDefault()
        resetAndClose()
      }}
      onClick={(e) => {
        if (e.target === dialogRef.current) resetAndClose()
      }}
    >
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          marginBottom: 16,
        }}
      >
        <div>
          <h3 id="capture-dialog-title" style={{ margin: 0, fontSize: 17 }}>
            Capture LinkedIn / X Post
          </h3>
          <p style={{ margin: '3px 0 0', fontSize: 12.5, color: 'var(--text-secondary)' }}>
            Paste a post or URL to log the person and generate a context-aware reply draft.
          </p>
        </div>
        <button
          type="button"
          className="btn btn-ghost btn-sm"
          onClick={resetAndClose}
          aria-label="Close"
        >
          <X size={18} />
        </button>
      </div>

      {error && <div className="error-banner">{error}</div>}

      <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        <div className="pill-bar">
          {(['linkedin', 'x'] as const).map((p) => (
            <button
              type="button"
              key={p}
              className={`pill ${platform === p ? 'active' : ''}`}
              onClick={() => setPlatform(p)}
            >
              {p === 'linkedin' ? 'LinkedIn' : 'X / Twitter'}
            </button>
          ))}
        </div>

        <div>
          <label className="field-label" htmlFor="capture-url">
            Post URL (optional)
          </label>
          <input
            id="capture-url"
            className="input"
            placeholder="https://www.linkedin.com/posts/..."
            value={url}
            onChange={(e) => setUrl(e.target.value)}
          />
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
          <div>
            <label className="field-label" htmlFor="capture-author">
              Author Name
            </label>
            <input
              id="capture-author"
              className="input"
              placeholder="e.g. Sarah Chen"
              value={authorName}
              onChange={(e) => setAuthorName(e.target.value)}
            />
          </div>
          <div>
            <label className="field-label" htmlFor="capture-handle">
              Author Handle
            </label>
            <input
              id="capture-handle"
              className="input"
              placeholder="e.g. @sarahchen"
              value={authorHandle}
              onChange={(e) => setAuthorHandle(e.target.value)}
            />
          </div>
        </div>

        <div>
          <label className="field-label" htmlFor="capture-title">
            Topic / Title (optional)
          </label>
          <input
            id="capture-title"
            className="input"
            placeholder="Short summary or hook"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
          />
        </div>

        <div>
          <label className="field-label" htmlFor="capture-content">
            Post Content *
          </label>
          <textarea
            id="capture-content"
            className="textarea"
            rows={4}
            autoFocus
            placeholder="Paste the LinkedIn or X post text here..."
            value={content}
            onChange={(e) => setContent(e.target.value)}
          />
        </div>

        <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 10, marginTop: 4 }}>
          <button type="button" className="btn" onClick={resetAndClose}>
            {generatedDraft ? 'Close' : 'Cancel'}
          </button>
          <button type="submit" className="btn btn-primary" disabled={submitting}>
            {submitting ? <Loader2 size={15} className="spin" /> : <Sparkles size={15} />}
            {submitting ? 'Analyzing & Drafting...' : 'Capture & Draft Reply'}
          </button>
        </div>
      </form>

      {generatedDraft && (
        <div
          className="card"
          style={{
            marginTop: 18,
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
            <span className="badge badge-accent">Instant Context-Aware Draft</span>
            <button type="button" className="btn btn-sm" onClick={handleCopy}>
              {copied ? <Check size={14} /> : <Copy size={14} />}
              {copied ? 'Copied' : 'Copy Draft'}
            </button>
          </div>
          <p style={{ margin: 0, fontSize: 13.5, whiteSpace: 'pre-wrap' }}>
            {generatedDraft.content}
          </p>
        </div>
      )}
    </dialog>
  )
}
