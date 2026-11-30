import { Link } from 'react-router-dom'
import { api, type ApplicationStatus } from '../../api'
import { useAuth } from '../../auth'
import { OpportunityRow } from '../../components/OpportunityRow'
import { APPLICATION_LABEL, ButtonLink, Card, EmptyState, ErrorBox, PageHeader, SkillChip, Spinner, useLoad } from '../../components/ui'

const STATUSES: ApplicationStatus[] = ['pending', 'under_review', 'shortlisted', 'accepted', 'rejected']

export default function StudentDashboard() {
  const { session } = useAuth()
  const { data, error, loading, reload } = useLoad(() => api.studentDashboard())

  if (loading) return <Spinner label="Loading your dashboard" />
  if (error || !data) return <ErrorBox error={error} onRetry={reload} />

  return (
    <>
      <PageHeader title={`Welcome, ${session?.fullName.split(' ')[0]}`} subtitle="Your best matches and where your applications stand." />

      <div className="grid gap-4 lg:grid-cols-3">
        <Card>
          <h2 className="text-sm font-semibold text-muted">Profile completeness</h2>
          <p className="mt-1 text-3xl font-bold tabular-nums">{data.completeness}%</p>
          <div className="mt-3 h-2 overflow-hidden rounded-full bg-canvas" role="progressbar" aria-valuenow={data.completeness} aria-valuemin={0} aria-valuemax={100} aria-label="Profile completeness">
            <div className="h-full rounded-full bg-brand-600" style={{ width: `${data.completeness}%` }} />
          </div>
          {data.completeness_missing.length > 0 ? (
            <p className="mt-3 text-sm text-muted">
              Add {data.completeness_missing.join(', ').toLowerCase()} to improve your recommendations.{' '}
              <Link to="/student/profile" className="font-semibold text-brand-700 hover:underline">
                Update profile
              </Link>
            </p>
          ) : (
            <p className="mt-3 text-sm text-muted">Your profile is complete.</p>
          )}
        </Card>

        <Card>
          <h2 className="text-sm font-semibold text-muted">My applications</h2>
          <ul className="mt-3 space-y-1.5">
            {STATUSES.map((s) => (
              <li key={s}>
                <Link to={`/student/applications?status=${s}`} className="flex items-center justify-between rounded-lg px-2 py-1 text-sm hover:bg-canvas">
                  <span>{APPLICATION_LABEL[s]}</span>
                  <span className="font-semibold tabular-nums">{data.application_counts[s]}</span>
                </Link>
              </li>
            ))}
          </ul>
        </Card>

        <Card>
          <h2 className="text-sm font-semibold text-muted">Most demanded skills</h2>
          {data.in_demand_skills.length ? (
            <>
              <p className="mt-1 text-sm text-muted">Required by the most open opportunities right now:</p>
              <ul className="mt-3 space-y-1.5">
                {data.in_demand_skills.map((s) => (
                  <li key={s.name} className="flex items-center justify-between gap-2 text-sm">
                    <SkillChip name={s.name} tone={s.have ? 'have' : 'neutral'} />
                    <span className="text-muted tabular-nums">
                      {s.listings} {s.listings === 1 ? 'listing' : 'listings'}{s.have ? ' · you have it' : ''}
                    </span>
                  </li>
                ))}
              </ul>
            </>
          ) : (
            <p className="mt-2 text-sm text-muted">No open opportunities yet.</p>
          )}
        </Card>
      </div>

      <div className="mt-8 flex items-center justify-between">
        <h2 className="text-lg font-bold">Recommended for you</h2>
        <Link to="/student/opportunities" className="text-sm font-semibold text-brand-700 hover:underline">
          Browse all
        </Link>
      </div>
      <div className="mt-3 space-y-3">
        {!data.has_skills ? (
          <EmptyState
            title="Add skills to start getting recommendations"
            text="Recommendations are based on your skills. Add the skills you have and the best matching opportunities will appear here."
            action={<ButtonLink to="/student/profile">Add your skills</ButtonLink>}
          />
        ) : data.recommended.length ? (
          data.recommended.map((o) => <OpportunityRow key={o.id} opp={o} />)
        ) : (
          <EmptyState
            title="No recommendations yet"
            text="No open opportunity matches your skills yet. Add more skills or browse all opportunities."
            action={<ButtonLink to="/student/opportunities" variant="secondary">Browse opportunities</ButtonLink>}
          />
        )}
      </div>
    </>
  )
}
