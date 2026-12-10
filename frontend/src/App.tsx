import { useEffect, useState } from 'react'
import { Loader2, Menu } from 'lucide-react'
import { api, getAuthToken, setAuthToken, setOnUnauthorized } from './api/client'
import { AuthScreen } from './components/AuthScreen'
import { CaptureModal } from './components/CaptureModal'
import { IntakeModal } from './components/IntakeModal'
import { Sidebar } from './components/Sidebar'
import { TutorialModal } from './components/TutorialModal'
import type { AuthUser, HealthStatus, NavView } from './types'
import { BriefingView } from './views/BriefingView'
import { BrandingView } from './views/BrandingView'
import { ConversationsView } from './views/ConversationsView'
import { PeopleView } from './views/PeopleView'
import { ProfileView } from './views/ProfileView'
import { SwarmView } from './views/SwarmView'

interface ToastItem {
  id: number
  message: string
  type: 'success' | 'error'
}

const VIEW_HEADERS: Record<NavView, { title: string; subtitle: string }> = {
  briefing: {
    title: 'Daily Pulse',
    subtitle: 'Your private intelligence briefing and source sync hub',
  },
  swarm: {
    title: '7-Agent Swarm Center',
    subtitle: 'Run and inspect all 7 specialized pagent AI helpers',
  },
  conversations: {
    title: 'Conversations & Drafts',
    subtitle: 'Review high-signal threads, context briefs, and learned-style replies',
  },
  people: {
    title: 'People & Relationships',
    subtitle: 'Mini-CRM with context research for discovered builders and peers',
  },
  branding: {
    title: 'Personal Branding',
    subtitle: 'LinkedIn posts, X threads, and tech discussions grounded in your work',
  },
  profile: {
    title: 'Profile & Sources',
    subtitle: 'Configure your background, voice, and live feeds',
  },
}

export function App() {
  const [user, setUser] = useState<AuthUser | null>(null)
  const [authChecking, setAuthChecking] = useState(true)
  const [tutorialOpen, setTutorialOpen] = useState(false)

  const [activeView, setActiveView] = useState<NavView>('briefing')
  const [theme, setTheme] = useState<'dark' | 'light'>('dark')
  const [health, setHealth] = useState<HealthStatus | null>(null)
  const [healthError, setHealthError] = useState(false)
  const [captureOpen, setCaptureOpen] = useState(false)
  const [intakeOpen, setIntakeOpen] = useState(false)
  const [mobileNavOpen, setMobileNavOpen] = useState(false)
  const [refreshToken, setRefreshToken] = useState(0)
  const [toasts, setToasts] = useState<ToastItem[]>([])

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
  }, [theme])

  useEffect(() => {
    setOnUnauthorized(() => {
      setUser(null)
    })
    return () => setOnUnauthorized(null)
  }, [])

  useEffect(() => {
    const token = getAuthToken()
    if (!token) {
      setAuthChecking(false)
      return
    }
    api
      .me()
      .then((u) => {
        setUser(u)
        if (!u.tutorial_completed) {
          setTutorialOpen(true)
        }
      })
      .catch(() => {
        setAuthToken(null)
        setUser(null)
      })
      .finally(() => setAuthChecking(false))
  }, [])

  useEffect(() => {
    let active = true
    const check = async () => {
      try {
        const h = await api.health()
        if (active) {
          setHealth(h)
          setHealthError(false)
        }
      } catch {
        if (active) setHealthError(true)
      }
    }
    check()
    const timer = setInterval(check, 30000)
    return () => {
      active = false
      clearInterval(timer)
    }
  }, [])

  const pushToast = (message: string, type: 'success' | 'error' = 'success') => {
    const id = Date.now() + Math.random()
    setToasts((prev) => [...prev, { id, message, type }])
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id))
    }, 3400)
  }

  const handleAuthenticated = (authedUser: AuthUser) => {
    setUser(authedUser)
    setActiveView('briefing')
    setRefreshToken((n) => n + 1)
    if (!authedUser.tutorial_completed) {
      setTutorialOpen(true)
    }
  }

  const handleLogout = () => {
    setAuthToken(null)
    setUser(null)
    setTutorialOpen(false)
  }

  const handleCompleteTutorial = async () => {
    setTutorialOpen(false)
    try {
      await api.completeTutorial()
      setUser((prev) => (prev ? { ...prev, tutorial_completed: true } : prev))
    } catch {
      // ignore if already completed
    }
  }

  if (authChecking) {
    return (
      <div
        style={{
          minHeight: '100vh',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          gap: 10,
          color: 'var(--text-secondary)',
        }}
      >
        <Loader2 size={20} className="spin" />
        <span>Loading pagent...</span>
      </div>
    )
  }

  if (!user) {
    return <AuthScreen onAuthenticated={handleAuthenticated} />
  }

  const header = VIEW_HEADERS[activeView]

  return (
    <div className="app-shell">
      <Sidebar
        user={user}
        activeView={activeView}
        onSelectView={setActiveView}
        theme={theme}
        onToggleTheme={() => setTheme((t) => (t === 'dark' ? 'light' : 'dark'))}
        health={health}
        healthError={healthError}
        onOpenCapture={() => {
          setCaptureOpen(true)
          setMobileNavOpen(false)
        }}
        onOpenTutorial={() => {
          setTutorialOpen(true)
          setMobileNavOpen(false)
        }}
        onLogout={handleLogout}
        mobileOpen={mobileNavOpen}
        onCloseMobile={() => setMobileNavOpen(false)}
      />

      <main className="main-area" onClick={() => mobileNavOpen && setMobileNavOpen(false)}>
        <header className="topbar">
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <button
              type="button"
              className="btn btn-sm mobile-menu-btn"
              onClick={(e) => {
                e.stopPropagation()
                setMobileNavOpen((o) => !o)
              }}
              aria-label="Toggle navigation"
            >
              <Menu size={16} />
            </button>
            <div className="topbar-title">
              <h2>{header.title}</h2>
              <p>{header.subtitle}</p>
            </div>
          </div>
        </header>

        <div className="content-scroll">
          {activeView === 'briefing' && (
            <BriefingView
              onNavigate={setActiveView}
              onOpenIntake={() => setIntakeOpen(true)}
              onToast={pushToast}
            />
          )}
          {activeView === 'swarm' && <SwarmView onToast={pushToast} />}
          {activeView === 'conversations' && (
            <ConversationsView
              onOpenCapture={() => setCaptureOpen(true)}
              onToast={pushToast}
              refreshToken={refreshToken}
            />
          )}
          {activeView === 'people' && (
            <PeopleView onToast={pushToast} refreshToken={refreshToken} />
          )}
          {activeView === 'branding' && <BrandingView onToast={pushToast} />}
          {activeView === 'profile' && (
            <ProfileView
              onOpenIntake={() => setIntakeOpen(true)}
              onToast={pushToast}
              refreshToken={refreshToken}
            />
          )}
        </div>
      </main>

      <CaptureModal
        open={captureOpen}
        onClose={() => setCaptureOpen(false)}
        onCaptured={(msg) => {
          pushToast(msg, 'success')
          setRefreshToken((n) => n + 1)
        }}
      />

      <IntakeModal
        open={intakeOpen}
        onClose={() => setIntakeOpen(false)}
        onSaved={() => setRefreshToken((n) => n + 1)}
        onToast={pushToast}
      />

      <TutorialModal
        open={tutorialOpen}
        onSkip={handleCompleteTutorial}
        onFinish={handleCompleteTutorial}
      />

      <div className="toast-container" aria-live="polite">
        {toasts.map((t) => (
          <div key={t.id} className={`toast ${t.type}`}>
            {t.message}
          </div>
        ))}
      </div>
    </div>
  )
}

export default App
