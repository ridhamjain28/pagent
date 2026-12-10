import {
  Activity,
  Bot,
  HelpCircle,
  LogOut,
  MessageSquare,
  Users,
  Sparkles,
  UserCog,
  Sun,
  Moon,
  PlusCircle,
} from 'lucide-react'
import type { AuthUser, HealthStatus, NavView } from '../types'

interface SidebarProps {
  user: AuthUser
  activeView: NavView
  onSelectView: (view: NavView) => void
  theme: 'dark' | 'light'
  onToggleTheme: () => void
  health: HealthStatus | null
  healthError: boolean
  onOpenCapture: () => void
  onOpenTutorial: () => void
  onLogout: () => void
  mobileOpen?: boolean
  onCloseMobile?: () => void
}

const NAV_ITEMS: { id: NavView; label: string; icon: typeof Activity }[] = [
  { id: 'briefing', label: 'Daily Pulse', icon: Activity },
  { id: 'swarm', label: 'Agent Swarm', icon: Bot },
  { id: 'conversations', label: 'Conversations & Drafts', icon: MessageSquare },
  { id: 'people', label: 'People & CRM', icon: Users },
  { id: 'branding', label: 'Personal Branding', icon: Sparkles },
  { id: 'profile', label: 'Profile & Sources', icon: UserCog },
]

export function Sidebar({
  user,
  activeView,
  onSelectView,
  theme,
  onToggleTheme,
  health,
  healthError,
  onOpenCapture,
  onOpenTutorial,
  onLogout,
  mobileOpen = false,
  onCloseMobile,
}: SidebarProps) {
  return (
    <aside className={`sidebar ${mobileOpen ? 'open' : ''}`}>
      <div className="brand">
        <div className="brand-mark">PA</div>
        <div className="brand-text">
          <h1>pagent</h1>
          <span>Private Agent</span>
        </div>
      </div>

      <button className="btn btn-primary" onClick={onOpenCapture} style={{ width: '100%' }}>
        <PlusCircle size={16} />
        Capture LinkedIn / X
      </button>

      <nav className="nav-list" aria-label="Primary navigation">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon
          const active = activeView === item.id
          return (
            <button
              key={item.id}
              className={`nav-item ${active ? 'active' : ''}`}
              onClick={() => {
                onSelectView(item.id)
                onCloseMobile?.()
              }}
            >
              <Icon size={17} />
              <span>{item.label}</span>
            </button>
          )
        })}
      </nav>

      <div className="sidebar-footer">
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            padding: '6px 10px',
            fontSize: 12.5,
            color: 'var(--text-secondary)',
          }}
        >
          <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>
            {user.display_name || user.username}
          </span>
          <span className="badge">@{user.username}</span>
        </div>

        <div className="health-pill" title={health?.db_path || 'Backend API status'}>
          <span
            className={`status-dot ${healthError ? 'err' : health ? 'ok' : 'loading'}`}
          />
          <span style={{ flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
            {healthError
              ? 'Backend Offline'
              : health
              ? health.llm_configured
                ? `${health.llm_provider || 'LLM'}: ${health.llm_model || 'Ready'}`
                : 'API Ready (Keyless)'
              : 'Connecting...'}
          </span>
        </div>

        <div style={{ display: 'flex', gap: 6 }}>
          <button
            className="btn btn-ghost btn-sm"
            onClick={onOpenTutorial}
            style={{ flex: 1, justifyContent: 'flex-start' }}
          >
            <HelpCircle size={15} />
            Tutorial
          </button>
          <button
            className="btn btn-ghost btn-sm"
            onClick={onToggleTheme}
            aria-label="Toggle color theme"
            title={theme === 'dark' ? 'Switch to Light Mode' : 'Switch to Dark Mode'}
          >
            {theme === 'dark' ? <Sun size={15} /> : <Moon size={15} />}
          </button>
          <button
            className="btn btn-ghost btn-sm"
            onClick={onLogout}
            aria-label="Log out"
            title="Log out"
          >
            <LogOut size={15} />
          </button>
        </div>
      </div>
    </aside>
  )
}
