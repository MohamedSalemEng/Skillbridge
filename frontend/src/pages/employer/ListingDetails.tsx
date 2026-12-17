import { Link, useParams } from 'react-router-dom'
import { LEVEL_NAME, api } from '../../api'
import { ButtonLink, Card, ErrorBox, ListingBadge, PageHeader, SkillChip, Spinner, TYPE_LABEL, formatDate, useLoad } from '../../components/ui'

const IMPORTANCE: Record<number, string> = { 1: 'Nice to have', 2: 'Useful', 3: 'Important', 4: 'Very important', 5: 'Essential' }

/** Read-only view of one of the employer's own listings, so they can recheck every detail they submitted. */
export default function ListingDetails() {
  const id = Number(useParams().id)
  const { data: l, error, loading, reload } = useLoad(() => api.myListing(id), [id])

  if (loading) return <Spinner label="Loading listing" />
  if (error || !l) return <ErrorBox error={error} onRetry={reload} />

  const decided = l.reviewed_at && (l.status === 'approved' || l.status === 'removed' || l.status === 'closed')
  const skills = [...l.skills].sort((a, b) => b.weight - a.weight || a.name.localeCompare(b.name))

  return (
    <>
      <p className="mb-3 text-sm">
        <Link to="/employer/listings" className="font-semibold text-brand-700 hover:underline">← My listings</Link>
      </p>
      <PageHeader
        title={l.title}
        subtitle={`${l.company_name} · ${TYPE_LABEL[l.type]}`}
        action={
          <div className="flex gap-2">
            <ButtonLink to={`/employer/applicants?listing=${l.id}`} variant="secondary">Applicants</ButtonLink>
            {l.status === 'pending_approval' && <ButtonLink to={`/employer/listings/${l.id}/edit`}>Edit</ButtonLink>}
          </div>
        }
      />

      <div className="mb-4 flex flex-wrap items-center gap-2 text-sm text-muted">
        <ListingBadge status={l.status} />
        <span>Submitted {formatDate(l.created_at)}</span>
        {decided && (
          <span>· {l.status === 'removed' ? 'Removed' : 'Approved'} {formatDate(l.reviewed_at!)}</span>
        )}
      </div>

      {l.status === 'pending_approval' && (
        <p role="status" className="mb-4 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          Waiting for an administrator to approve it. Students cannot see it yet, and you can still edit it.
        </p>
      )}
      {l.status === 'removed' && l.removal_reason && (
        <p role="status" className="mb-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-900">
          Removed by an administrator. Reason: {l.removal_reason}
        </p>
      )}

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <h2 className="text-sm font-semibold text-muted">Description</h2>
          <p className="mt-2 whitespace-pre-line text-sm">{l.description}</p>

          <h2 className="mt-6 text-sm font-semibold text-muted">Required skills</h2>
          <p className="mt-1 text-xs text-muted">Students are matched against these skills; higher importance counts more in the match score.</p>
          <ul className="mt-3 divide-y divide-line">
            {skills.map((s) => (
              <li key={s.skill_id} className="flex items-center justify-between gap-3 py-2 text-sm">
                <SkillChip name={s.name} />
                <span className="text-right text-muted">
                  {IMPORTANCE[s.weight]} ({s.weight}/5)
                  <span className="block text-xs">{s.min_level > 1 ? `${LEVEL_NAME[s.min_level]} level or higher` : 'Any level'}</span>
                </span>
              </li>
            ))}
          </ul>
        </Card>

        <Card>
          <h2 className="text-sm font-semibold text-muted">Details</h2>
          <dl className="mt-3 space-y-3 text-sm">
            {[
              ['Type', TYPE_LABEL[l.type]],
              ['Location', l.location],
              ['Duration', l.duration],
              ['Positions', String(l.positions)],
              ['Application deadline', formatDate(l.deadline)],
            ].map(([k, v]) => (
              <div key={k}>
                <dt className="text-xs uppercase tracking-wide text-muted">{k}</dt>
                <dd className="font-medium">{v}</dd>
              </div>
            ))}
          </dl>
        </Card>
      </div>
    </>
  )
}
