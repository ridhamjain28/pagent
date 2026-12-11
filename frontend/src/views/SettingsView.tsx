import { useEffect, useState, type FormEvent } from 'react'
import { Database, KeyRound, Loader2, Save, Shield, Sparkles, Trash2 } from 'lucide-react'
import { api } from '../api/client'
import {
  asList,
  type HealthStatus,
  type KeyProvider,
  type KeySlotStatus,
  type Profile,
  type UserKeysStatus,
  type UserKeysUpdate,
} from '../types'

interface SettingsViewProps {
  health: HealthStatus | null
  onToast: (msg: string, type?: 'success' | 'error') => void
  refreshToken: number
}

function toList(value: string): string[] {
  return value
    .split(/[\n,]/)
    .map((s) => s.trim())
    .filter(Boolean)
}

const KEY_PROVIDERS: { id: KeyProvider; label: string; placeholder: string }[] = [
  { id: 'openrouter', label: 'OpenRouter', placeholder: 'sk-or-v1-...' },
  { id: 'gemini', label: 'Google Gemini', placeholder: 'AIza...' },
  { id: 'openai', label: 'OpenAI', placeholder: 'sk-...' },
  { id: 'anthropic', label: 'Anthropic', placeholder: 'sk-ant-...' },
  { id: 'gnews', label: 'GNews.io', placeholder: 'gnews token...' },
]

function readKeySlot(status: UserKeysStatus | null, provider: KeyProvider): KeySlotStatus {
  if (!status) return { configured: false }
  const nested = status[provider]
  if (nested && typeof nested === 'object') return nested
  const cfg = status[`${provider}_configured` as keyof UserKeysStatus]
  const hint = status[`${provider}_hint` as keyof UserKeysStatus]
  return {
    configured: Boolean(cfg),
    hint: typeof hint === 'string' ? hint : null,
  }
}

export function SettingsView({ health, onToast, refreshToken }: SettingsViewProps) {
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [savingKeys, setSavingKeys] = useState(false)
  const [parsing, setParsing] = useState(false)
  const [bioInput, setBioInput] = useState('')
  const [error, setError] = useState<string | null>(null)

  // BYOK state
  const [keysStatus, setKeysStatus] = useState<UserKeysStatus | null>(null)
  const [preferredProvider, setPreferredProvider] = useState('auto')
  const [preferredModel, setPreferredModel] = useState('')
  const [keyInputs, setKeyInputs] = useState<Record<KeyProvider, string>>({
    openrouter: '',
    gemini: '',
    openai: '',
    anthropic: '',
    gnews: '',
  })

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

  const applyProfile = (p: Profile) => {
    setName(p.name || '')
    setHeadline(p.headline || '')
    setBackground(p.background || '')
    setVoiceStyle(p.voice_style || '')
    setSkillsText(asList(p.skills).join(', '))
    setInterestsText(asList(p.interests).join(', '))
    setProjectsText(asList(p.projects).join('\n'))
    setSubredditsText(asList(p.subreddits).join(', '))
    setHnQueriesText(asList(p.hn_queries).join(', '))
    setGithubQueriesText(asList(p.github_queries).join(', '))
    setRssFeedsText(asList(p.rss_feeds).join('\n'))
  }

  useEffect(() => {
    const load = async () => {
      setLoading(true)
      setError(null)
      try {
        const [p, k] = await Promise.all([
          api.getProfile(),
          api.getKeys().catch(() => null),
        ])
        applyProfile(p)
        if (k) {
          setKeysStatus(k)
          setPreferredProvider(k.preferred_provider || 'auto')
          setPreferredModel(k.preferred_model || '')
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to load settings')
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [refreshToken])

  const handleSaveKeys = async () => {
    setSavingKeys(true)
    try {
      const payload: UserKeysUpdate = {
        preferred_provider: preferredProvider,
        preferred_model: preferredModel.trim() || null,
      }
      if (keyInputs.openrouter.trim()) payload.openrouter_api_key = keyInputs.openrouter.trim()
      if (keyInputs.gemini.trim()) payload.gemini_api_key = keyInputs.gemini.trim()
      if (keyInputs.openai.trim()) payload.openai_api_key = keyInputs.openai.trim()
      if (keyInputs.anthropic.trim()) payload.anthropic_api_key = keyInputs.anthropic.trim()
      if (keyInputs.gnews.trim()) payload.gnews_api_key = keyInputs.gnews.trim()

      const updated = await api.updateKeys(payload)
      setKeysStatus(updated)
      setKeyInputs({ openrouter: '', gemini: '', openai: '', anthropic: '', gnews: '' })
      onToast('API keys encrypted & saved to your account', 'success')
    } catch (err) {
      onToast(err instanceof Error ? err.message : 'Failed to save API keys', 'error')
    } finally {
      setSavingKeys(false)
    }
  }

  const handleDeleteKey = async (provider: KeyProvider) => {
    setSavingKeys(true)
    try {
      const updated = await api.deleteKey(provider)
      setKeysStatus(updated)
      onToast(`Removed ${provider} key`, 'success')
    } catch (err) {
      onToast(err instanceof Error ? err.message : 'Failed to remove key', 'error')
    } finally {
      setSavingKeys(false)
    }
  }

  const handleAutoFill = async () => {
    if (!bioInput.trim()) return
    setParsing(true)
    try {
      const parsed = await api.parseProfile(bioInput.trim())
      applyProfile(parsed)
      onToast('Auto-filled profile & sources — click Save to persist', 'success')
    } catch (err) {
      onToast(err instanceof Error ? err.message : 'Failed to parse bio', 'error')
    } finally {
      setParsing(false)
    }
  }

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
      onToast('Settings & sources saved', 'success')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save settings')
      onToast('Failed to save settings', 'error')
    } finally {
      setSaving(false)
    }
  }

  if (loading) {
    return (
      <div className="card" style={{ padding: 40, textAlign: 'center', color: 'var(--text-secondary)' }}>
        <Loader2 size={20} className="spin" />
      </div>
    )
  }

  const storageBackend = health?.storage_backend || 'sqlite'
  const isPostgres = storageBackend.includes('postgres')

  return (
    <form onSubmit={handleSave} style={{ display: 'flex', flexDirection: 'column', gap: 18, maxWidth: 920 }}>
      {/* My AI & News API Keys (BYOK) */}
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
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <KeyRound size={16} />
              <h3 style={{ margin: 0, fontSize: 15 }}>My AI &amp; News API Keys</h3>
            </div>
            <p
              style={{
                margin: '4px 0 0',
                fontSize: 12.5,
                color: 'var(--text-secondary)',
                display: 'flex',
                alignItems: 'center',
                gap: 6,
              }}
            >
              <Shield size={13} color="var(--success)" />
              Your API keys are encrypted and private to your account — no other user can see or
              use them.
            </p>
          </div>
          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={handleSaveKeys}
            disabled={savingKeys}
          >
            {savingKeys ? <Loader2 size={14} className="spin" /> : <Save size={14} />}
            {savingKeys ? 'Saving Keys...' : 'Save My Keys'}
          </button>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
          <div>
            <label className="field-label" htmlFor="preferred-provider">
              Preferred AI Provider
            </label>
            <select
              id="preferred-provider"
              className="select"
              value={preferredProvider}
              onChange={(e) => setPreferredProvider(e.target.value)}
            >
              <option value="auto">Auto (use my configured key)</option>
              <option value="openrouter">OpenRouter</option>
              <option value="gemini">Google Gemini</option>
              <option value="openai">OpenAI</option>
              <option value="anthropic">Anthropic</option>
              <option value="ollama">Local Ollama</option>
            </select>
          </div>
          <div>
            <label className="field-label" htmlFor="preferred-model">
              Model (optional)
            </label>
            <input
              id="preferred-model"
              className="input"
              value={preferredModel}
              onChange={(e) => setPreferredModel(e.target.value)}
              placeholder="e.g. nvidia/nemotron-3-ultra-550b-a55b:free"
            />
          </div>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          {KEY_PROVIDERS.map((p) => {
            const slot = readKeySlot(keysStatus, p.id)
            return (
              <div
                key={p.id}
                style={{
                  display: 'grid',
                  gridTemplateColumns: 'minmax(150px, 210px) 1fr auto',
                  gap: 10,
                  alignItems: 'center',
                  padding: '8px 10px',
                  borderRadius: 8,
                  background: 'var(--bg-surface-elevated)',
                  border: '1px solid var(--border-subtle)',
                }}
              >
                <div style={{ display: 'flex', flexDirection: 'column', gap: 3 }}>
                  <span style={{ fontSize: 13, fontWeight: 600 }}>{p.label}</span>
                  {slot.configured ? (
                    <span className="badge badge-success" style={{ width: 'fit-content' }}>
                      Configured {slot.hint ? `(${slot.hint})` : ''}
                    </span>
                  ) : (
                    <span className="badge" style={{ width: 'fit-content' }}>
                      Not set
                    </span>
                  )}
                </div>

                <input
                  type="password"
                  className="input"
                  autoComplete="new-password"
                  placeholder={slot.configured ? 'Paste new key to replace...' : p.placeholder}
                  value={keyInputs[p.id]}
                  onChange={(e) =>
                    setKeyInputs((prev) => ({ ...prev, [p.id]: e.target.value }))
                  }
                />

                {slot.configured && (
                  <button
                    type="button"
                    className="btn btn-danger btn-sm"
                    disabled={savingKeys}
                    onClick={() => handleDeleteKey(p.id)}
                  >
                    <Trash2 size={13} />
                    Remove
                  </button>
                )}
              </div>
            )
          })}
        </div>
      </div>

      {/* Cloud Persistence Status */}
      <div
        className="card"
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 12,
          flexWrap: 'wrap',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <Database size={17} />
          <div>
            <div style={{ fontSize: 13.5, fontWeight: 600 }}>Cloud Persistence Status</div>
            <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
              {isPostgres
                ? 'Connected to Supabase PostgreSQL — your data persists across serverless deployments.'
                : 'Running on local SQLite. On Vercel, add DATABASE_URL from Supabase so data persists across cold starts.'}
            </div>
          </div>
        </div>
        <span className={`badge ${isPostgres ? 'badge-success' : 'badge-warning'}`}>
          {storageBackend}
        </span>
      </div>

      {/* Inline Auto-fill from Bio / Resume */}
      <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
        <div>
          <h3 style={{ margin: 0, fontSize: 15 }}>Auto-fill from Bio / Resume</h3>
          <p style={{ margin: '2px 0 0', fontSize: 12.5, color: 'var(--text-secondary)' }}>
            Paste your bio, resume, or project notes and let AI populate the fields below.
          </p>
        </div>
        <textarea
          className="textarea"
          rows={3}
          value={bioInput}
          onChange={(e) => setBioInput(e.target.value)}
          placeholder="Paste a bio or brain dump here..."
        />
        <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
          <button
            type="button"
            className="btn"
            disabled={parsing || !bioInput.trim()}
            onClick={handleAutoFill}
          >
            {parsing ? <Loader2 size={14} className="spin" /> : <Sparkles size={14} />}
            {parsing ? 'Extracting...' : 'Auto-fill with AI'}
          </button>
        </div>
      </div>

      {error && <div className="error-banner">{error}</div>}

      <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
        <h3 style={{ margin: 0, fontSize: 15 }}>Identity &amp; Voice</h3>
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
          <label className="field-label">Background &amp; Bio</label>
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
        <h3 style={{ margin: 0, fontSize: 15 }}>Live Ingestion Sources</h3>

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
          {saving ? 'Saving...' : 'Save Settings & Sources'}
        </button>
      </div>

      {/* Free News & AI API Key Setup Guide */}
      <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
        <div>
          <h3 style={{ margin: 0, fontSize: 15 }}>Free News &amp; AI API Key Setup Guide</h3>
          <p style={{ margin: '3px 0 0', fontSize: 12.5, color: 'var(--text-secondary)' }}>
            pagent works out of the box with free live news &amp; research sources. Add optional
            free-tier keys in your environment (<code>.env</code> or Vercel Environment Variables)
            for even richer coverage.
          </p>
        </div>

        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
            gap: 12,
          }}
        >
          <div
            style={{
              padding: 12,
              borderRadius: 8,
              background: 'var(--bg-surface-elevated)',
              border: '1px solid var(--border-subtle)',
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 6 }}>
              <strong style={{ fontSize: 13 }}>Built-in Free Sources</strong>
              <span className="badge badge-success">No Key Needed</span>
            </div>
            <div style={{ fontSize: 12, color: 'var(--text-secondary)', lineHeight: 1.5 }}>
              Google News RSS, Hacker News, Dev.to, arXiv, and GitHub — automatically personalized
              from your profile description, skills, and interests.
            </div>
          </div>

          <div
            style={{
              padding: 12,
              borderRadius: 8,
              background: 'var(--bg-surface-elevated)',
              border: '1px solid var(--border-subtle)',
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 6 }}>
              <strong style={{ fontSize: 13 }}>OpenRouter (Free AI)</strong>
              <span className="badge">OPENROUTER_API_KEY</span>
            </div>
            <ol style={{ margin: 0, paddingLeft: 16, fontSize: 12, color: 'var(--text-secondary)', lineHeight: 1.55 }}>
              <li>Visit <code>openrouter.ai/keys</code> and create a free account.</li>
              <li>Click &quot;Create Key&quot; and copy the token.</li>
              <li>Set <code>OPENROUTER_API_KEY</code> in <code>.env</code> or Vercel.</li>
            </ol>
          </div>

          <div
            style={{
              padding: 12,
              borderRadius: 8,
              background: 'var(--bg-surface-elevated)',
              border: '1px solid var(--border-subtle)',
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 6 }}>
              <strong style={{ fontSize: 13 }}>Google Gemini (Free Tier)</strong>
              <span className="badge">GEMINI_API_KEY</span>
            </div>
            <ol style={{ margin: 0, paddingLeft: 16, fontSize: 12, color: 'var(--text-secondary)', lineHeight: 1.55 }}>
              <li>Open <code>aistudio.google.com/apikey</code>.</li>
              <li>Click &quot;Create API key&quot; for a free-tier project.</li>
              <li>Set <code>GEMINI_API_KEY</code> in <code>.env</code> or Vercel.</li>
            </ol>
          </div>

          <div
            style={{
              padding: 12,
              borderRadius: 8,
              background: 'var(--bg-surface-elevated)',
              border: '1px solid var(--border-subtle)',
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 6 }}>
              <strong style={{ fontSize: 13 }}>GNews.io (Optional News)</strong>
              <span className={`badge ${health?.gnews_configured ? 'badge-success' : ''}`}>
                {health?.gnews_configured ? 'Configured' : 'GNEWS_API_KEY'}
              </span>
            </div>
            <ol style={{ margin: 0, paddingLeft: 16, fontSize: 12, color: 'var(--text-secondary)', lineHeight: 1.55 }}>
              <li>Sign up at <code>gnews.io</code> (free tier: 100 req/day).</li>
              <li>Copy your API token from the dashboard.</li>
              <li>Set <code>GNEWS_API_KEY</code> in <code>.env</code> or Vercel.</li>
            </ol>
          </div>
        </div>
      </div>
    </form>
  )
}
