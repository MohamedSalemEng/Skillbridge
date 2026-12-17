import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { api, type ApplicationStatus } from '../../api'
import { APPLICATION_LABEL, Card, ErrorBox, PageHeader, Spinner, useLoad } from '../../components/ui'

/** UC-28, FR-19: platform totals. The four tiles are the ones the use case names. */
export default function AdminDashboard() {
  const { data, error, loading, reload } = useLoad(() => api.adminStats())
  if (loading) return <Spinner label="Loading statistics" />
  if (error || !data) return <ErrorBox error={error} onRetry={reload} />

  const statuses = Object.keys(APPLICATION_LABEL) as ApplicationStatus[]
  const maxApps = Math.max(1, ...statuses.map((s) => data.applications_by_status[s] ?? 0))

  return (
    <>
      <PageHeader title="Platform overview" subtitle="Totals across SkillBridge, counted live." />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Tile label="Students" value={data.students} to="/admin/users?role=student" />
        <Tile label="Employers" value={data.employers} to="/admin/users?role=employer" />
        <Tile label="Listings pending approval" value={data.pending_listings} to="/admin/listings?tab=pending_approval"
          accent={data.pending_listings > 0} hint={data.pending_listings ? 'Review now' : 'Nothing waiting'} />
        <Tile label="Approved listings" value={data.approved_listings} to="/admin/listings?tab=approved" />
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-[1fr_20rem]">
        <Card>
          <div className="flex items-baseline justify-between">
            <h2 className="text-sm font-semibold text-muted">Applications by status</h2>
            <span className="text-sm text-muted">{data.applications} in total</span>
          </div>
          <ul className="mt-4 space-y-2.5">
            {statuses.map((s) => {
              const n = data.applications_by_status[s] ?? 0
              return (
                <li key={s} className="grid grid-cols-[7rem_1fr_2.5rem] items-center gap-3 text-sm">
                  <span>{APPLICATION_LABEL[s]}</span>
                  <span className="h-2 rounded-full bg-slate-100">
                    <span className="block h-2 rounded-full bg-brand-500" style={{ width: `${(n / maxApps) * 100}%` }} />
                  </span>
                  <span className="text-right tabular-nums">{n}</span>
                </li>
              )
            })}
          </ul>
        </Card>
        <Card>
          <h2 className="text-sm font-semibold text-muted">Accounts and activity</h2>
          <dl className="mt-3 space-y-2 text-sm">
            <Row label="New accounts, last 30 days" value={data.new_users_30_days} />
            <Row label="Waiting for email confirmation" value={data.unverified_users} to="/admin/users?status=unverified" />
            <Row label="Suspended accounts" value={data.suspended_users} to="/admin/users?status=suspended" />
            <Row label="Accepted placements" value={data.accepted_placements} />
            <Row label="Upcoming interviews" value={data.upcoming_interviews} />
          </dl>
        </Card>
      </div>
    </>
  )
}

function Tile({ label, value, to, hint, accent = false }: { label: string; value: number; to: string; hint?: string; accent?: boolean }) {
  return (
    <Link to={to} className={`rounded-xl border bg-white p-5 transition hover:shadow-sm ${accent ? 'border-amber-300 ring-1 ring-amber-200' : 'border-line hover:border-brand-300'}`}>
      <p className="text-sm font-medium text-muted">{label}</p>
      <p className="mt-1 text-3xl font-bold tabular-nums">{value}</p>
      {hint && <p className={`mt-1 text-xs font-semibold ${accent ? 'text-amber-800' : 'text-muted'}`}>{hint} →</p>}
    </Link>
  )
}

function Row({ label, value, to }: { label: string; value: number; to?: string }): ReactNode {
  return (
    <div className="flex items-center justify-between gap-3">
      <dt className="text-muted">{label}</dt>
      <dd className="font-semibold tabular-nums">{to && value > 0 ? <Link to={to} className="text-brand-700 hover:underline">{value}</Link> : value}</dd>
    </div>
  )
}
