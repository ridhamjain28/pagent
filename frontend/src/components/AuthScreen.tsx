import { useState, type FormEvent } from 'react'
import { Loader2, Lock, Sparkles, User, UserPlus } from 'lucide-react'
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
      setError('Please enter both a username and password.')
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
    <div
      style={{
        minHeight: '100vh',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: 20,
        background: 'var(--bg-app)',
      }}
    >
      <div className="card" style={{ width: '100%', maxWidth: 440, padding: 28 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 18 }}>
          <div className="brand-mark" style={{ width: 42, height: 42, fontSize: 16 }}>
            PA
          </div>
          <div>
            <h1 style={{ margin: 0, fontSize: 22, letterSpacing: '0.02em' }}>pagent</h1>
            <div style={{ fontSize: 13, color: 'var(--text-secondary)' }}>
              Private Agent · Your personal 7-AI helper team
            </div>
          </div>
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
            Log In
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
            Sign Up
          </button>
        </div>

        {error && <div className="error-banner">{error}</div>}

        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div>
            <label className="field-label">Username</label>
            <input
              className="input"
              placeholder="e.g. user1"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              autoComplete="username"
            />
          </div>

          {mode === 'register' && (
            <div>
              <label className="field-label">Display Name (optional)</label>
              <input
                className="input"
                placeholder="How should pagent call you?"
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
              />
            </div>
          )}

          <div>
            <label className="field-label">Password</label>
            <input
              type="password"
              className="input"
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
              <Loader2 size={16} className="spin" />
            ) : mode === 'login' ? (
              <Lock size={16} />
            ) : (
              <UserPlus size={16} />
            )}
            {loading
              ? 'Please wait...'
              : mode === 'login'
              ? 'Log In to pagent'
              : 'Create My Private Account'}
          </button>
        </form>

        <div
          style={{
            marginTop: 20,
            padding: 14,
            borderRadius: 12,
            background: 'var(--bg-surface-elevated)',
            border: '1px solid var(--border-subtle)',
          }}
        >
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 6,
              fontSize: 12.5,
              fontWeight: 600,
              marginBottom: 8,
            }}
          >
            <Sparkles size={14} color="var(--accent-hover)" />
            Demo Accounts (one-click fill)
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
            <button type="button" className="btn btn-sm" onClick={() => fillDemo('user1')}>
              <User size={13} />
              user1 / pagent123
            </button>
            <button type="button" className="btn btn-sm" onClick={() => fillDemo('user2')}>
              <User size={13} />
              user2 / pagent123
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}
