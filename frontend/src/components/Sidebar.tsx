import {
  HelpCircle,
  LogOut,
  Moon,
  PenTool,
  PlusCircle,
  Radar,
  Settings,
  Sun,
  Users,
  Zap,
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

const PRIMARY_NAV: { id: NavView; label: string; icon: typeof Zap }[] = [
  { id: 'today', label: 'Today', icon: Zap },
  { id: 'radar', label: 'Radar', icon: Radar },
  { id: 'studio', label: 'Studio', icon: PenTool },
  { id: 'network', label: 'Network', icon: Users },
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
          <span>Marketing &amp; Networking OS</span>
        </div>
      </div>

      <button className="btn btn-primary" onClick={onOpenCapture} style={{ width: '100%' }}>
        <PlusCircle size={15} />
        Capture Post
      </button>

      <nav className="nav-list" aria-label="Primary navigation">
        {PRIMARY_NAV.map((item) => {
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
              <Icon size={16} />
              <span>{item.label}</span>
            </button>
          )
        })}

        <div
          style={{
            margin: '10px 4px 4px',
            borderTop: '1px solid var(--border-subtle)',
            paddingTop: 10,
          }}
        >
          <button
            className={`nav-item ${activeView === 'settings' ? 'active' : ''}`}
            style={{ width: '100%' }}
            onClick={() => {
              onSelectView('settings')
              onCloseMobile?.()
            }}
          >
            <Settings size={16} />
            <span>Settings</span>
          </button>
        </div>
      </nav>

      <div className="sidebar-footer">
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            padding: '4px 8px',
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
