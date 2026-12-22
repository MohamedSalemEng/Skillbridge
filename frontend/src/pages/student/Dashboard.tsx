import { Link } from 'react-router-dom'
import { LEVEL_NAME, api, type ApplicationStatus } from '../../api'
import { useAuth } from '../../auth'
import { OpportunityRow } from '../../components/OpportunityRow'
import { APPLICATION_LABEL, ButtonLink, Card, EmptyState, ErrorBox, PageHeader, Spinner, useLoad } from '../../components/ui'

const MY_SKILLS_SHOWN = 5
const STATUSES: ApplicationStatus[] = ['pending', 'shortlisted', 'accepted', 'rejected']

export default function StudentDashboard() {
  const { session } = useAuth()
  const { data, error, loading, reload } = useLoad(() => api.studentDashboard())

  if (loading) return <Spinner label="Loading your dashboard" />
  if (error || !data) return <ErrorBox error={error} onRetry={reload} />

  return (
    <>
      <PageHeader title={`Welcome, ${session?.fullName.split(' ')[0]}`} subtitle="Your best matches and where your applications stand." />

      <div className="grid gap-4 md:grid-cols-2">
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
          <div className="flex items-baseline justify-between gap-2">
            <h2 className="text-sm font-semibold text-muted">Your skills</h2>
            {data.my_skills.length > 0 && (
              <Link to="/student/growth" className="text-xs font-semibold text-brand-700 hover:underline">
                Update levels
              </Link>
            )}
          </div>
          {data.my_skills.length ? (
            <>
              <ul className="mt-4 space-y-3.5">
                {data.my_skills.slice(0, MY_SKILLS_SHOWN).map((s) => (
                  <li key={s.name}>
                    <div className="flex items-center gap-2 text-sm">
                      <span className="min-w-0 flex-1 truncate font-medium" title={s.name}>{s.name}</span>
                      <span className="shrink-0 rounded-full bg-brand-50 px-2 py-0.5 text-xs font-semibold text-brand-700 ring-1 ring-brand-200">{LEVEL_NAME[s.level]}</span>
                    </div>
                    <div className="mt-1.5 flex items-center gap-2">
                      <div className="flex flex-1 gap-1" role="img" aria-label={`Level ${s.level} of 4`}>
                        {[1, 2, 3, 4].map((n) => (
                          <span key={n} className={`h-1.5 flex-1 rounded-full ${n <= s.level ? 'bg-brand-500' : 'bg-slate-100'}`} />
                        ))}
                      </div>
                      <span className={`w-24 shrink-0 text-right text-xs tabular-nums ${s.listings ? 'text-emerald-700' : 'text-muted'}`}>
                        {s.listings ? `wanted by ${s.listings}` : 'not in demand'}
                      </span>
                    </div>
                  </li>
                ))}
              </ul>
              {data.my_skills.length > MY_SKILLS_SHOWN && (
                <Link to="/student/growth" className="mt-3 inline-block text-xs font-semibold text-brand-700 hover:underline">
                  +{data.my_skills.length - MY_SKILLS_SHOWN} more in My growth
                </Link>
              )}
            </>
          ) : (
            <p className="mt-2 text-sm text-muted">
              No skills yet.{' '}
              <Link to="/student/profile" className="font-semibold text-brand-700 hover:underline">Add your skills</Link>
            </p>
          )}
        </Card>

        <Card>
          <div className="flex items-baseline justify-between gap-2">
            <h2 className="text-sm font-semibold text-muted">Most demanded skills</h2>
            {data.open_listing_count > 0 && (
              <span className="text-xs text-muted">of {data.open_listing_count} open {data.open_listing_count === 1 ? 'listing' : 'listings'}</span>
            )}
          </div>
          {data.in_demand_skills.length ? (
            <ol className="mt-4 space-y-3.5">
              {data.in_demand_skills.map((s, i) => {
                const share = data.open_listing_count ? Math.round((100 * s.listings) / data.open_listing_count) : 0
                return (
                  <li key={s.name}>
                    <div className="flex items-center gap-2 text-sm">
                      <span className="w-4 shrink-0 text-xs font-semibold text-muted tabular-nums">{i + 1}</span>
                      <span className="min-w-0 flex-1 truncate font-medium" title={s.name}>{s.name}</span>
                      {s.have ? (
                        <span className="shrink-0 rounded-full bg-emerald-50 px-2 py-0.5 text-xs font-semibold text-emerald-700 ring-1 ring-emerald-200">✓ You have it</span>
                      ) : (
                        <Link to="/student/profile" className="shrink-0 rounded-full px-2 py-0.5 text-xs font-semibold text-brand-700 ring-1 ring-brand-200 hover:bg-brand-50" aria-label={`Add ${s.name} to your skills`}>
                          + Add
                        </Link>
                      )}
                    </div>
                    <div className="mt-1.5 flex items-center gap-2 pl-6">
                      <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-slate-100" role="presentation">
                        <div className={`h-full rounded-full ${s.have ? 'bg-emerald-500' : 'bg-brand-500'}`} style={{ width: `${share}%` }} />
                      </div>
                      <span className="w-24 shrink-0 text-right text-xs text-muted tabular-nums">
                        {s.listings} {s.listings === 1 ? 'listing' : 'listings'}
                      </span>
                    </div>
                  </li>
                )
              })}
            </ol>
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
            title="No current openings match your skills"
            text="None of the open opportunities asks for the skills on your profile right now. New listings are matched as soon as they are approved, and you can still browse everything that is open."
            action={<ButtonLink to="/student/opportunities" variant="secondary">Browse opportunities</ButtonLink>}
          />
        )}
      </div>
    </>
  )
}
