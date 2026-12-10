import { useEffect, useState, type FormEvent } from 'react'
import { Loader2, Save, Wand2 } from 'lucide-react'
import { api } from '../api/client'
import type { Profile } from '../types'

interface ProfileViewProps {
  onOpenIntake: () => void
  onToast: (msg: string, type?: 'success' | 'error') => void
  refreshToken: number
}

function toList(value: string): string[] {
  return value
    .split(/[\n,]/)
    .map((s) => s.trim())
    .filter(Boolean)
}

function fromList(arr?: string[]): string {
  return (arr || []).join(', ')
}

export function ProfileView({ onOpenIntake, onToast, refreshToken }: ProfileViewProps) {
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const [name, setName] = useState('')
  const [headline, setHeadline] = useState('')
  const [background, setBackground] = useState('')
  const [voiceStyle, setVoiceStyle] = useState('')
  const [skillsText, setSkillsText] = useState('')
  const [interestsText, setInterestsText] = useState('')
  const [projectsText, setProjectsText] = useState('')
  const [subredditsText, setSubredditsText] = useState('')
  const [hnQueriesText, setHnQueriesText] = useState('')
  const [githubQueriesText, setGithubQueriesText] = useState('')
  const [rssFeedsText, setRssFeedsText] = useState('')

  useEffect(() => {
    const load = async () => {
      setLoading(true)
      setError(null)
      try {
        const p = await api.getProfile()
        setName(p.name || '')
        setHeadline(p.headline || '')
        setBackground(p.background || '')
        setVoiceStyle(p.voice_style || '')
        setSkillsText(fromList(p.skills))
        setInterestsText(fromList(p.interests))
        setProjectsText((p.projects || []).join('\n'))
        setSubredditsText(fromList(p.subreddits))
        setHnQueriesText(fromList(p.hn_queries))
        setGithubQueriesText(fromList(p.github_queries))
        setRssFeedsText((p.rss_feeds || []).join('\n'))
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to load profile')
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [refreshToken])

  const handleSave = async (e: FormEvent) => {
    e.preventDefault()
    setSaving(true)
    setError(null)
    try {
      const payload: Profile = {
        name: name.trim(),
        headline: headline.trim(),
        background: background.trim(),
        voice_style: voiceStyle.trim(),
        skills: toList(skillsText),
        interests: toList(interestsText),
        projects: projectsText
          .split('\n')
          .map((s) => s.trim())
          .filter(Boolean),
        subreddits: toList(subredditsText),
        hn_queries: toList(hnQueriesText),
        github_queries: toList(githubQueriesText),
        rss_feeds: rssFeedsText
          .split('\n')
          .map((s) => s.trim())
          .filter(Boolean),
      }
      await api.updateProfile(payload)
      onToast('Profile & ingestion sources saved', 'success')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save profile')
      onToast('Failed to save profile', 'error')
    } finally {
      setSaving(false)
    }
  }

  if (loading) {
    return (
      <div className="card" style={{ padding: 40, textAlign: 'center', color: 'var(--text-secondary)' }}>
        <Loader2 size={20} className="spin" />
        <div style={{ marginTop: 8 }}>Loading profile & sources...</div>
      </div>
    )
  }

  return (
    <form onSubmit={handleSave} style={{ display: 'flex', flexDirection: 'column', gap: 18, maxWidth: 920 }}>
      <div
        className="card"
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 14,
          flexWrap: 'wrap',
          borderColor: 'var(--accent)',
          background: 'var(--accent-soft)',
        }}
      >
        <div>
          <strong style={{ fontSize: 15 }}>Quick AI Onboarding</strong>
          <div style={{ fontSize: 13, color: 'var(--text-secondary)', marginTop: 2 }}>
            Paste a bio, resume, or brain dump and let Domain Intelligence auto-fill your profile
            and sources.
          </div>
        </div>
        <button type="button" className="btn btn-primary" onClick={onOpenIntake}>
          <Wand2 size={15} />
          Tell pagent About You
        </button>
      </div>

      {error && <div className="error-banner">{error}</div>}

      <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
        <h3 style={{ margin: 0, fontSize: 16 }}>Identity & Voice</h3>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
          <div>
            <label className="field-label">Your Name</label>
            <input className="input" value={name} onChange={(e) => setName(e.target.value)} />
          </div>
          <div>
            <label className="field-label">Headline / Role</label>
            <input
              className="input"
              value={headline}
              onChange={(e) => setHeadline(e.target.value)}
              placeholder="e.g. AI Systems Engineer & Founder"
            />
          </div>
        </div>

        <div>
          <label className="field-label">Background & Bio</label>
          <textarea
            className="textarea"
            rows={3}
            value={background}
            onChange={(e) => setBackground(e.target.value)}
          />
        </div>

        <div>
          <label className="field-label">Voice Style (how pagent should sound)</label>
          <input
            className="input"
            value={voiceStyle}
            onChange={(e) => setVoiceStyle(e.target.value)}
            placeholder="e.g. Concise, technical, curious, builder-oriented, zero hype"
          />
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
          <div>
            <label className="field-label">Skills (comma-separated)</label>
            <input
              className="input"
              value={skillsText}
              onChange={(e) => setSkillsText(e.target.value)}
            />
          </div>
          <div>
            <label className="field-label">Interests (comma-separated)</label>
            <input
              className="input"
              value={interestsText}
              onChange={(e) => setInterestsText(e.target.value)}
            />
          </div>
        </div>

        <div>
          <label className="field-label">Active Projects (one per line)</label>
          <textarea
            className="textarea"
            rows={3}
            value={projectsText}
            onChange={(e) => setProjectsText(e.target.value)}
          />
        </div>
      </div>

      <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
        <h3 style={{ margin: 0, fontSize: 16 }}>Live Ingestion Sources</h3>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
          <div>
            <label className="field-label">Subreddits (comma-separated, without r/)</label>
            <input
              className="input"
              value={subredditsText}
              onChange={(e) => setSubredditsText(e.target.value)}
              placeholder="LocalLLaMA, MachineLearning, SaaS"
            />
          </div>
          <div>
            <label className="field-label">Hacker News Queries (comma-separated)</label>
            <input
              className="input"
              value={hnQueriesText}
              onChange={(e) => setHnQueriesText(e.target.value)}
              placeholder="ai agents, developer tools, sqlite"
            />
          </div>
        </div>

        <div>
          <label className="field-label">GitHub Repository Queries (comma-separated)</label>
          <input
            className="input"
            value={githubQueriesText}
            onChange={(e) => setGithubQueriesText(e.target.value)}
            placeholder="multi-agent python, local llm cli"
          />
        </div>

        <div>
          <label className="field-label">RSS / Atom Feed URLs (one per line)</label>
          <textarea
            className="textarea mono"
            rows={3}
            value={rssFeedsText}
            onChange={(e) => setRssFeedsText(e.target.value)}
            placeholder="https://simonwillison.net/atom/everything/"
          />
        </div>
      </div>

      <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
        <button type="submit" className="btn btn-primary" disabled={saving}>
          {saving ? <Loader2 size={15} className="spin" /> : <Save size={15} />}
          {saving ? 'Saving...' : 'Save Profile & Sources'}
        </button>
      </div>
    </form>
  )
}
