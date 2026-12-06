import { useEffect, useState, type ReactNode } from 'react'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { api, ApiError } from '../api'
import { cx } from './ui'

const icon = (d: string) => (
  <svg viewBox="0 0 24 24" className="size-5 shrink-0" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    <path d={d} />
  </svg>
)

const NAV: { to: string; label: string; icon: ReactNode; end?: boolean }[] = [
  { to: '/', label: 'Dashboard', end: true, icon: icon('M4 13a8 8 0 0116 0M12 13l4-4M5 19h14') },
  { to: '/people', label: 'People', icon: icon('M9 11a3 3 0 100-6 3 3 0 000 6zM3 19c0-3 3-5 6-5s6 2 6 5M16 5a3 3 0 010 6M18 14c2 .5 3 2 3 5') },
  { to: '/messages', label: 'Messages', icon: icon('M4 6h16v12H4zM4 7l8 6 8-6') },
  { to: '/pipeline', label: 'Pipeline', icon: icon('M4 5h5v14H4zM11 5h5v9h-5zM18 5h2v6h-2z') },
  { to: '/profile', label: 'Profile', icon: icon('M4 5h16v14H4zM8 10a2 2 0 100 .01M6 16c0-1.5 1-2 2-2s2 .5 2 2M14 9h4M14 13h4') },
]

function useTheme() {
  const [dark, setDark] = useState(() => {
    const saved = localStorage.getItem('proofr-theme')
    return saved === 'dark'
  })
  useEffect(() => {
    document.documentElement.classList.toggle('dark', dark)
    localStorage.setItem('proofr-theme', dark ? 'dark' : 'light')
  }, [dark])
  return [dark, () => setDark((d) => !d)] as const
}

export default function Layout() {
  const [dark, toggle] = useTheme()
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem('nav') === 'collapsed')
  const navigate = useNavigate()
  const { pathname } = useLocation()

  useEffect(() => localStorage.setItem('nav', collapsed ? 'collapsed' : 'open'), [collapsed])

  // Onboarding gate: no profile yet -> send the user to /profile first.
  useEffect(() => {
    if (pathname === '/profile') return
    let cancelled = false
    api
      .getDashboard()
      .then((d) => {
        if (!cancelled && !d.has_profile) navigate('/profile', { replace: true })
      })
      .catch((e) => {
        if (!(e instanceof ApiError)) throw e
      })
    return () => {
      cancelled = true
    }
  }, [pathname, navigate])

  return (
    <div className="flex h-full gap-4 p-4">
      <aside
        className={cx(
          'flex shrink-0 flex-col rounded-2xl border border-line bg-card p-3 transition-[width]',
          collapsed ? 'w-[72px]' : 'w-60',
        )}
      >
        <div className="mb-4 flex items-center justify-between px-1.5 pt-1">
          <div className="flex items-center gap-2.5">
            <span className="flex size-9 items-center justify-center rounded-xl bg-accent text-white">
              <svg viewBox="0 0 24 24" className="size-5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M4 6h16v12H4z" />
                <path d="M4 7l8 6 8-6" />
              </svg>
            </span>
            {!collapsed && <span className="text-lg font-bold tracking-tight">Proofr</span>}
          </div>
          {!collapsed && (
            <button onClick={() => setCollapsed(true)} aria-label="Collapse sidebar" className="rounded-lg p-1.5 text-muted hover:bg-soft">
              {icon('M15 6l-6 6 6 6')}
            </button>
          )}
        </div>
        {collapsed && (
          <button onClick={() => setCollapsed(false)} aria-label="Expand sidebar" className="mx-auto mb-3 rounded-lg p-1.5 text-muted hover:bg-soft">
            {icon('M9 6l6 6-6 6')}
          </button>
        )}

        <nav className="flex flex-1 flex-col gap-1">
          {NAV.map((n) => (
            <NavLink
              key={n.to}
              to={n.to}
              end={n.end}
              title={n.label}
              className={({ isActive }) =>
                cx(
                  'flex h-11 items-center gap-3 rounded-xl px-3 text-sm font-semibold transition',
                  collapsed && 'justify-center px-0',
                  isActive ? 'bg-accent-soft text-accent' : 'text-muted hover:bg-soft hover:text-fg',
                )
              }
            >
              {n.icon}
              {!collapsed && n.label}
            </NavLink>
          ))}
        </nav>

        <button
          onClick={toggle}
          title="Toggle light / dark"
          aria-label="Toggle light or dark theme"
          className={cx(
            'flex h-11 items-center gap-3 rounded-xl px-3 text-sm font-semibold text-muted transition hover:bg-soft hover:text-fg',
            collapsed && 'justify-center px-0',
          )}
        >
          {dark ? icon('M12 4v2M12 18v2M4 12h2M18 12h2M6.3 6.3l1.4 1.4M16.3 16.3l1.4 1.4M6.3 17.7l1.4-1.4M16.3 7.7l1.4-1.4M12 8a4 4 0 100 8 4 4 0 000-8z') : icon('M20 14.5A8 8 0 019.5 4 8 8 0 1020 14.5z')}
          {!collapsed && (dark ? 'Light mode' : 'Dark mode')}
        </button>
      </aside>

      <main className="min-w-0 flex-1 overflow-y-auto rounded-2xl">
        <div className="mx-auto max-w-[1400px] pb-8">
          <Outlet />
        </div>
      </main>
    </div>
  )
}
