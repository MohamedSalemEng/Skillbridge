import { useState } from 'react'
import { Link, NavLink, Navigate, Outlet, useNavigate } from 'react-router-dom'
import { HOME, useAuth } from '../auth'
import type { Role } from '../api'
import { NotificationBell } from './NotificationBell'

const NAV: Record<Role, { to: string; label: string; end?: boolean }[]> = {
  student: [
    { to: '/student', label: 'Dashboard', end: true },
    { to: '/student/opportunities', label: 'Opportunities' },
    { to: '/student/applications', label: 'Applications' },
    { to: '/student/interviews', label: 'Interviews' },
    { to: '/student/calendar', label: 'Calendar' },
    { to: '/student/growth', label: 'My growth' },
    { to: '/student/cv', label: 'CV & portfolio' },
    { to: '/student/profile', label: 'Profile' },
  ],
  employer: [
    { to: '/employer', label: 'Dashboard', end: true },
    { to: '/employer/listings', label: 'Listings' },
    { to: '/employer/post', label: 'New listing' },
    { to: '/employer/applicants', label: 'Applicants' },
    { to: '/employer/interviews', label: 'Interviews' },
    { to: '/employer/calendar', label: 'Calendar' },
    { to: '/employer/feedback', label: 'Feedback' },
    { to: '/employer/reviews', label: 'Reviews' },
    { to: '/employer/company', label: 'Company' },
  ],
  admin: [
    { to: '/admin', label: 'Dashboard', end: true },
    { to: '/admin/listings', label: 'Listings' },
    { to: '/admin/users', label: 'Users' },
  ],
}

export function Logo({ to = '/' }: { to?: string }) {
  return (
    <Link to={to} className="flex items-center gap-2 text-lg font-bold tracking-tight">
      <span aria-hidden className="grid size-7 place-items-center rounded-lg bg-brand-600 text-sm text-white">
        S
      </span>
      SkillBridge
    </Link>
  )
}

/** Shell for a logged-in portal. Redirects visitors to Login and users of another role to their own home page. */
export function PortalLayout({ role }: { role: Role }) {
  const { session, logout } = useAuth()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)

  if (!session) return <Navigate to="/login" replace />
  if (session.role !== role) return <Navigate to={HOME[session.role]} replace />

  const link = ({ isActive }: { isActive: boolean }) =>
    `rounded-lg px-2.5 py-2 text-sm font-medium transition-colors ${isActive ? 'bg-brand-50 text-brand-700' : 'text-muted hover:bg-canvas hover:text-ink'}`

  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-40 border-b border-line bg-white/95 backdrop-blur print:hidden">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3">
          <Logo to={HOME[role]} />
          <nav aria-label="Main" className="hidden items-center gap-0.5 lg:flex">
            {NAV[role].map((n) => (
              <NavLink key={n.to} to={n.to} end={n.end} className={link}>
                {n.label}
              </NavLink>
            ))}
          </nav>
          <div className="flex items-center gap-2">
            {role !== 'admin' && <NotificationBell />}
            <span className="hidden text-sm text-muted sm:block lg:hidden">
              {session.fullName} · <span className="capitalize">{role}</span>
            </span>
            <button
              onClick={() => {
                logout()
                navigate('/login')
              }}
              className="rounded-lg border border-line px-3 py-1.5 text-sm font-semibold hover:bg-canvas"
            >
              Log out
            </button>
            <button
              aria-label="Menu"
              aria-expanded={open}
              onClick={() => setOpen((o) => !o)}
              className="rounded-lg border border-line px-2.5 py-1.5 text-sm lg:hidden"
            >
              ☰
            </button>
          </div>
        </div>
        {open && (
          <nav aria-label="Mobile" className="flex flex-col gap-1 border-t border-line px-4 py-2 lg:hidden">
            {NAV[role].map((n) => (
              <NavLink key={n.to} to={n.to} end={n.end} className={link} onClick={() => setOpen(false)}>
                {n.label}
              </NavLink>
            ))}
          </nav>
        )}
      </header>
      <main className="mx-auto max-w-6xl px-4 py-8 print:max-w-none print:p-0">
        <Outlet />
      </main>
    </div>
  )
}
