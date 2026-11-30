import { Fragment, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { ApiError, api, type Applicant, type ApplicationStatus } from '../../api'
import { useToast } from '../../components/toast'
import { APPLICATION_LABEL, EmptyState, ErrorBox, MatchBadge, PageHeader, Select, SkillChip, Spinner, formatDate, useLoad } from '../../components/ui'

const STATUSES = Object.keys(APPLICATION_LABEL) as ApplicationStatus[]

export default function Applicants() {
  const toast = useToast()
  const [params, setParams] = useSearchParams()
  const listings = useLoad(() => api.myListings())
  // Open on the chosen listing, otherwise on the first one that already has applicants.
  const selected =
    Number(params.get('listing')) ||
    (listings.data?.find((l) => l.applicant_count > 0) ?? listings.data?.[0])?.id

  const applicants = useLoad(() => (selected ? api.applicants(selected) : Promise.resolve([] as Applicant[])), [selected])
  const [rows, setRows] = useState<Applicant[]>([])
  const [open, setOpen] = useState<number | null>(null)
  useEffect(() => setRows(applicants.data ?? []), [applicants.data])

  async function changeStatus(row: Applicant, status: ApplicationStatus) {
    const before = row.status
    setRows((rs) => rs.map((r) => (r.application_id === row.application_id ? { ...r, status } : r)))
    try {
      await api.setStatus(row.application_id, status)
      toast(`${row.full_name}: ${APPLICATION_LABEL[status]}`)
    } catch (err) {
      setRows((rs) => rs.map((r) => (r.application_id === row.application_id ? { ...r, status: before } : r)))
      toast(err instanceof ApiError ? err.message : 'Could not update the status.', 'error')
    }
  }

  if (listings.loading) return <Spinner />
  if (listings.error || !listings.data) return <ErrorBox error={listings.error} onRetry={listings.reload} />
  if (listings.data.length === 0) return <EmptyState title="No listings yet" text="Applicants appear here once students apply to your listings." />

  return (
    <>
      <PageHeader title="Applicants" subtitle="You make every decision. The match score and missing skills are there to help you compare." />
      <label className="mb-4 flex max-w-lg flex-col gap-1 text-sm font-medium">
        Opportunity
        <Select value={selected} onChange={(e) => setParams({ listing: e.target.value })}>
          {listings.data.map((l) => (
            <option key={l.id} value={l.id}>
              {l.title} ({l.applicant_count})
            </option>
          ))}
        </Select>
      </label>

      {applicants.loading ? (
        <Spinner />
      ) : applicants.error ? (
        <ErrorBox error={applicants.error} onRetry={applicants.reload} />
      ) : rows.length === 0 ? (
        <EmptyState title="No applications yet" text="When students apply, they appear here with their match score." />
      ) : (
        <div className="overflow-x-auto rounded-xl border border-line bg-white">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-line bg-canvas text-xs uppercase tracking-wide text-muted">
              <tr>
                <th className="px-4 py-3">Applicant</th>
                <th className="px-4 py-3">Match</th>
                <th className="px-4 py-3">Missing skills</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3" />
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {rows.map((r) => (
                <Fragment key={r.application_id}>
                  <tr className="align-top">
                    <td className="px-4 py-3">
                      <p className="font-medium">{r.full_name}</p>
                      <p className="text-xs text-muted">{[r.university, r.major].filter(Boolean).join(' · ') || 'No academic details'}</p>
                      <p className="text-xs text-muted">Applied {formatDate(r.created_at)}</p>
                    </td>
                    <td className="px-4 py-3">
                      <MatchBadge score={r.match.score} />
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex max-w-xs flex-wrap gap-1">
                        {r.match.missing.length === 0 ? <span className="text-xs text-muted">None</span> : r.match.missing.map((m) => <SkillChip key={m.skill_id} name={m.name} weight={m.weight} tone="missing" />)}
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <Select aria-label={`Status of ${r.full_name}`} value={r.status} onChange={(e) => changeStatus(r, e.target.value as ApplicationStatus)} className="w-40">
                        {STATUSES.map((s) => (
                          <option key={s} value={s}>
                            {APPLICATION_LABEL[s]}
                          </option>
                        ))}
                      </Select>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button className="font-semibold text-brand-700 hover:underline" aria-expanded={open === r.application_id} onClick={() => setOpen(open === r.application_id ? null : r.application_id)}>
                        {open === r.application_id ? 'Hide profile' : 'Profile'}
                      </button>
                    </td>
                  </tr>
                  {open === r.application_id && (
                    <tr className="bg-canvas/60">
                      <td colSpan={5} className="px-4 py-3">
                        <p className="text-xs font-semibold uppercase tracking-wide text-muted">Skills</p>
                        <div className="mt-1 flex flex-wrap gap-1">
                          {r.skills.length ? r.skills.map((s) => <SkillChip key={s} name={s} />) : <span className="text-sm text-muted">No skills listed.</span>}
                        </div>
                        <p className="mt-3 text-xs font-semibold uppercase tracking-wide text-muted">Interests</p>
                        <p className="text-sm">{r.interests || 'Not provided'}</p>
                      </td>
                    </tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}
