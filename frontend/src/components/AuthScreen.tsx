import { useState, type FormEvent } from 'react'
import { ArrowRight, Bot, Layers, Loader2, Lock, ShieldCheck, User, UserPlus } from 'lucide-react'
import { api, setAuthToken } from '../api/client'
import type { AuthUser } from '../types'

interface AuthScreenProps {
  onAuthenticated: (user: AuthUser) => void
}

export function AuthScreen({ onAuthenticated }: AuthScreenProps) {
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [displayName, setDisplayName] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault()
    if (!username.trim() || !password) {
      setError('Enter both a username and password.')
      return
    }
    setLoading(true)
    setError(null)
    try {
      const res =
        mode === 'login'
          ? await api.login(username.trim(), password)
          : await api.register(username.trim(), password, displayName.trim() || undefined)
      setAuthToken(res.token)
      onAuthenticated(res.user)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed')
    } finally {
      setLoading(false)
    }
  }

  const fillDemo = (demoUser: string) => {
    setMode('login')
    setUsername(demoUser)
    setPassword('pagent123')
    setError(null)
  }

  return (
    <div className="auth-shell">
      <section className="auth-hero">
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <div className="brand-mark">PA</div>
          <span style={{ fontWeight: 700, fontSize: 15, letterSpacing: '-0.02em' }}>pagent</span>
        </div>

        <div style={{ maxWidth: 460 }}>
          <span className="badge" style={{ marginBottom: 16 }}>
            Private Agent · 7-Agent Intelligence
          </span>
          <h1 style={{ fontSize: 38, lineHeight: 1.12, margin: '0 0 16px' }}>
            Your private team of 7 AI helpers.
          </h1>
          <p style={{ margin: '0 0 28px', fontSize: 15, color: 'var(--text-secondary)', lineHeight: 1.6 }}>
            Discover high-signal conversations across Reddit, Hacker News, GitHub, and RSS — and
            draft authentic replies in your own voice with full human-in-the-loop control.
          </p>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <div style={{ display: 'flex', alignItems: 'flex-start', gap: 12 }}>
              <Bot size={18} style={{ marginTop: 2, flexShrink: 0 }} />
              <div>
                <div style={{ fontSize: 13.5, fontWeight: 600 }}>7 Specialized Agents</div>
                <div style={{ fontSize: 12.5, color: 'var(--text-secondary)' }}>
                  Domain intelligence, people discovery, context research, and personal branding.
                </div>
              </div>
            </div>
            <div style={{ display: 'flex', alignItems: 'flex-start', gap: 12 }}>
              <ShieldCheck size={18} style={{ marginTop: 2, flexShrink: 0 }} />
              <div>
                <div style={{ fontSize: 13.5, fontWeight: 600 }}>Isolated Per-User Workspace</div>
                <div style={{ fontSize: 12.5, color: 'var(--text-secondary)' }}>
                  Your profile, contacts, drafts, and feedback memory stay strictly private.
                </div>
              </div>
            </div>
            <div style={{ display: 'flex', alignItems: 'flex-start', gap: 12 }}>
              <Layers size={18} style={{ marginTop: 2, flexShrink: 0 }} />
              <div>
                <div style={{ fontSize: 13.5, fontWeight: 600 }}>You Approve Every Draft</div>
                <div style={{ fontSize: 12.5, color: 'var(--text-secondary)' }}>
                  Zero auto-posting. Edit, approve, or dismiss — pagent learns from every choice.
                </div>
              </div>
            </div>
          </div>
        </div>

        <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>
          pagent · Private Personal Intelligence &amp; Networking
        </div>
      </section>

      <section className="auth-panel-wrap">
        <div className="card" style={{ width: '100%', maxWidth: 410, padding: 28 }}>
          <div style={{ marginBottom: 20 }}>
            <h2 style={{ margin: '0 0 4px', fontSize: 21 }}>
              {mode === 'login' ? 'Sign in to pagent' : 'Create your account'}
            </h2>
            <p style={{ margin: 0, fontSize: 13, color: 'var(--text-secondary)' }}>
              {mode === 'login'
                ? 'Enter your credentials or pick a demo account below.'
                : 'Start with a clean, private workspace.'}
            </p>
          </div>

          <div className="pill-bar" style={{ marginBottom: 18 }}>
            <button
              type="button"
              className={`pill ${mode === 'login' ? 'active' : ''}`}
              style={{ flex: 1 }}
              onClick={() => {
                setMode('login')
                setError(null)
              }}
            >
              Sign In
            </button>
            <button
              type="button"
              className={`pill ${mode === 'register' ? 'active' : ''}`}
              style={{ flex: 1 }}
              onClick={() => {
                setMode('register')
                setError(null)
              }}
            >
              Create Account
            </button>
          </div>

          {error && <div className="error-banner">{error}</div>}

          <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 13 }}>
            <div>
              <label className="field-label" htmlFor="auth-username">
                Username
              </label>
              <input
                id="auth-username"
                className="input"
                required
                minLength={2}
                placeholder="e.g. user1"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                autoComplete="username"
              />
            </div>

            {mode === 'register' && (
              <div>
                <label className="field-label" htmlFor="auth-display-name">
                  Display Name (optional)
                </label>
                <input
                  id="auth-display-name"
                  className="input"
                  placeholder="How should pagent call you?"
                  value={displayName}
                  onChange={(e) => setDisplayName(e.target.value)}
                />
              </div>
            )}

            <div>
              <label className="field-label" htmlFor="auth-password">
                Password
              </label>
              <input
                id="auth-password"
                type="password"
                className="input"
                required
                minLength={4}
                placeholder="••••••••"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
              />
            </div>

            <button
              type="submit"
              className="btn btn-primary"
              disabled={loading}
              style={{ marginTop: 4, padding: '10px 14px' }}
            >
              {loading ? (
                <Loader2 size={15} className="spin" />
              ) : mode === 'login' ? (
                <Lock size={15} />
              ) : (
                <UserPlus size={15} />
              )}
              {loading
                ? 'Signing in...'
                : mode === 'login'
                ? 'Sign In'
                : 'Create Private Workspace'}
              {!loading && <ArrowRight size={14} />}
            </button>
          </form>

          <div
            style={{
              marginTop: 20,
              padding: 12,
              borderRadius: 10,
              background: 'var(--bg-surface-elevated)',
              border: '1px solid var(--border-subtle)',
            }}
          >
            <div style={{ fontSize: 12, fontWeight: 600, marginBottom: 8, color: 'var(--text-secondary)' }}>
              Quick-fill Demo Accounts
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
              <button type="button" className="btn btn-sm" onClick={() => fillDemo('user1')}>
                <User size={13} />
                user1
              </button>
              <button type="button" className="btn btn-sm" onClick={() => fillDemo('user2')}>
                <User size={13} />
                user2
              </button>
            </div>
          </div>
        </div>
      </section>
    </div>
  )
}
