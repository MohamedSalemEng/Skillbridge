import { Fragment, useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { ApiError, LEVEL_NAME, api, type Applicant, type ApplicantFilters, type ApplicationStatus } from '../../api'
import { INTERVIEW_LABEL, InterviewForm, isActive } from '../../components/hiring'
import { openPdf } from '../../components/CvUpload'
import { useToast } from '../../components/toast'
import { APPLICATION_LABEL, Button, EmptyState, ErrorBox, Input, MatchBadge, Modal, PageHeader, Select, SkillChip, Spinner, formatDate, formatDateTime, useLoad } from '../../components/ui'

const STATUSES = Object.keys(APPLICATION_LABEL) as ApplicationStatus[]
const OPEN: ApplicationStatus[] = ['pending', 'under_review', 'shortlisted']
const FILTER_KEYS = ['skill', 'min_score', 'university', 'grad_from', 'grad_to', 'min_projects', 'has_experience', 'status', 'sort'] as const
const MAX_COMPARE = 4

/** Reads the filters from the address bar, so a filtered list can be bookmarked or shared. */
function filtersFrom(params: URLSearchParams): ApplicantFilters {
  const num = (k: string) => (params.get(k) ? Number(params.get(k)) : null)
  return {
    skill: params.getAll('skill'),
    min_score: num('min_score'),
    university: params.get('university') ?? '',
    grad_from: num('grad_from'),
    grad_to: num('grad_to'),
    min_projects: num('min_projects'),
    has_experience: params.has('has_experience') ? params.get('has_experience') === 'true' : null,
    status: (params.get('status') as ApplicationStatus) ?? '',
    sort: (params.get('sort') as ApplicantFilters['sort']) ?? 'score',
  }
}

export default function Applicants() {
  const toast = useToast()
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const listings = useLoad(() => api.myListings())
  const selected =
    Number(params.get('listing')) ||
    (listings.data?.find((l) => l.applicant_count > 0) ?? listings.data?.[0])?.id
  const filters = useMemo(() => filtersFrom(params), [params])
  const filterKey = params.toString()

  const listing = useLoad(() => (selected ? api.myListing(selected) : Promise.resolve(null)), [selected])
  const applicants = useLoad(() => (selected ? api.applicants(selected, filters) : Promise.resolve([] as Applicant[])), [selected, filterKey])
  const [rows, setRows] = useState<Applicant[]>([])
  const [open, setOpen] = useState<number | null>(null)
  const [picked, setPicked] = useState<number[]>([])
  const [inviting, setInviting] = useState<Applicant | null>(null)
  useEffect(() => setRows(applicants.data ?? []), [applicants.data])
  useEffect(() => setPicked([]), [selected])

  const total = listings.data?.find((l) => l.id === selected)?.applicant_count ?? 0
  const activeFilters = FILTER_KEYS.filter((k) => k !== 'sort' && params.has(k)).length

  function update(changes: Record<string, string | string[] | null>) {
    const next = new URLSearchParams(params)
    if (selected) next.set('listing', String(selected))
    for (const [k, v] of Object.entries(changes)) {
      next.delete(k)
      if (Array.isArray(v)) v.forEach((x) => next.append(k, x))
      else if (v !== null && v !== '') next.set(k, v)
    }
    setParams(next, { replace: true })
  }

  async function changeStatus(row: Applicant, status: ApplicationStatus) {
    const before = row.status
    setRows((rs) => rs.map((r) => (r.application_id === row.application_id ? { ...r, status } : r)))
    try {
      await api.setStatus(row.application_id, status)
      toast(`${row.full_name}: ${APPLICATION_LABEL[status]}`)
      if (status === 'accepted' || status === 'rejected') applicants.reload() // open invitations were closed
    } catch (err) {
      setRows((rs) => rs.map((r) => (r.application_id === row.application_id ? { ...r, status: before } : r)))
      toast(err instanceof ApiError ? err.message : 'Could not update the status.', 'error')
    }
  }

  function togglePick(id: number) {
    setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : p.length >= MAX_COMPARE ? p : [...p, id]))
  }

  if (listings.loading) return <Spinner />
  if (listings.error || !listings.data) return <ErrorBox error={listings.error} onRetry={listings.reload} />
  if (listings.data.length === 0) return <EmptyState title="No listings yet" text="Applicants appear here once students apply to your listings." />

  return (
    <>
      <PageHeader title="Applicants" subtitle="You make every decision. Filters, match scores and the comparison are there to help you choose." />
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

      {total > 0 && <FilterBar filters={filters} requiredSkills={listing.data?.skills ?? []} activeCount={activeFilters} update={update} />}

      {applicants.loading ? (
        <Spinner />
      ) : applicants.error ? (
        <ErrorBox error={applicants.error} onRetry={applicants.reload} />
      ) : total === 0 ? (
        <EmptyState title="No applications yet" text="When students apply, they appear here with their match score." />
      ) : (
        <>
          <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm text-muted" aria-live="polite">
              Showing <strong className="text-ink">{rows.length}</strong> of {total} {total === 1 ? 'applicant' : 'applicants'}
              {picked.length > 0 && <> · {picked.length} selected to compare</>}
            </p>
            <Button
              variant="secondary"
              disabled={picked.length < 2}
              title={picked.length < 2 ? 'Tick 2 to 4 applicants to compare them' : undefined}
              onClick={() => navigate(`/employer/applicants/compare?listing=${selected}&ids=${picked.join(',')}`)}
            >
              Compare {picked.length >= 2 ? `(${picked.length})` : ''}
            </Button>
          </div>
          {rows.length === 0 ? (
            <EmptyState
              title="No applicant matches these filters"
              text="Loosen a filter or clear them all."
              action={<Button variant="secondary" onClick={() => update(Object.fromEntries(FILTER_KEYS.map((k) => [k, null])))}>Clear filters</Button>}
            />
          ) : (
            <div className="overflow-x-auto rounded-xl border border-line bg-white">
              <table className="w-full min-w-[860px] text-left text-sm">
                <thead className="border-b border-line bg-canvas text-xs uppercase tracking-wide text-muted">
                  <tr>
                    <th className="w-10 px-4 py-3"><span className="sr-only">Compare</span></th>
                    <th className="px-4 py-3">Applicant</th>
                    <th className="px-4 py-3">Match</th>
                    <th className="px-4 py-3">Gaps</th>
                    <th className="px-4 py-3">Interview</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3" />
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {rows.map((r) => {
                    const gaps = [...r.match.partial, ...r.match.missing]
                    const isPicked = picked.includes(r.application_id)
                    return (
                      <Fragment key={r.application_id}>
                        <tr className={`align-top ${isPicked ? 'bg-brand-50/40' : ''}`}>
                          <td className="px-4 py-3">
                            <input
                              type="checkbox"
                              className="mt-1 size-4 accent-brand-600"
                              aria-label={`Compare ${r.full_name}`}
                              checked={isPicked}
                              disabled={!isPicked && picked.length >= MAX_COMPARE}
                              onChange={() => togglePick(r.application_id)}
                            />
                          </td>
                          <td className="px-4 py-3">
                            <p className="font-medium">{r.full_name}</p>
                            <p className="text-xs text-muted">
                              {[r.university, r.major, r.graduation_year && `Class of ${r.graduation_year}`].filter(Boolean).join(' · ') || 'No academic details'}
                            </p>
                            <div className="mt-1.5 flex flex-wrap gap-1.5 text-xs">
                              <Fact>{r.project_count} {r.project_count === 1 ? 'project' : 'projects'}</Fact>
                              {r.experience_count > 0 && <Fact>{r.experience_count} experience</Fact>}
                              {r.has_cv && <Fact>CV attached</Fact>}
                              {r.certificate_count > 0 && <Fact>{r.certificate_count} {r.certificate_count === 1 ? 'certificate' : 'certificates'}</Fact>}
                              {r.feedback && (
                                <span className="rounded-full bg-amber-50 px-2 py-0.5 font-medium text-amber-800 ring-1 ring-amber-200" title="Feedback from past employers that the student chose to show">
                                  ★ {r.feedback.average.toFixed(1)} from {r.feedback.count} past {r.feedback.count === 1 ? 'employer' : 'employers'}
                                </span>
                              )}
                            </div>
                          </td>
                          <td className="px-4 py-3"><MatchBadge score={r.match.score} /></td>
                          <td className="px-4 py-3">
                            <div className="flex max-w-[15rem] flex-wrap gap-1">
                              {gaps.length === 0 ? (
                                <span className="text-xs text-muted">None</span>
                              ) : (
                                gaps.map((m) => <SkillChip key={m.skill_id} name={m.name} weight={m.weight} tone={m.your_level ? 'partial' : 'missing'} minLevel={m.min_level} />)
                              )}
                            </div>
                          </td>
                          <td className="px-4 py-3">
                            {r.interview && isActive(r.interview.status) ? (
                              <Link to="/employer/interviews" className="text-xs font-semibold text-brand-700 hover:underline">
                                {INTERVIEW_LABEL[r.interview.status]}
                                {r.interview.scheduled_at && <span className="block font-normal text-muted">{formatDateTime(r.interview.scheduled_at)}</span>}
                              </Link>
                            ) : OPEN.includes(r.status) ? (
                              <Button variant="secondary" className="!px-2.5 !py-1 text-xs" onClick={() => setInviting(r)}>
                                {r.interview ? 'Invite again' : 'Invite'}
                              </Button>
                            ) : (
                              <span className="text-xs text-muted">{r.interview ? INTERVIEW_LABEL[r.interview.status] : '—'}</span>
                            )}
                          </td>
                          <td className="px-4 py-3">
                            <Select aria-label={`Status of ${r.full_name}`} value={r.status} onChange={(e) => changeStatus(r, e.target.value as ApplicationStatus)} className="!w-36">
                              {STATUSES.map((s) => (
                                <option key={s} value={s}>{APPLICATION_LABEL[s]}</option>
                              ))}
                            </Select>
                          </td>
                          <td className="px-4 py-3 text-right">
                            <button className="font-semibold text-brand-700 hover:underline" aria-expanded={open === r.application_id} onClick={() => setOpen(open === r.application_id ? null : r.application_id)}>
                              {open === r.application_id ? 'Hide' : 'Profile'}
                            </button>
                          </td>
                        </tr>
                        {open === r.application_id && (
                          <tr className="bg-canvas/60">
                            <td />
                            <td colSpan={6} className="px-4 py-3">
                              <p className="text-xs font-semibold uppercase tracking-wide text-muted">Skills</p>
                              <div className="mt-1 flex flex-wrap gap-1">
                                {r.skill_levels.length ? r.skill_levels.map((s) => <SkillChip key={s.id} name={`${s.name} · ${LEVEL_NAME[s.level]}`} />) : <span className="text-sm text-muted">No skills listed.</span>}
                              </div>
                              <p className="mt-3 text-xs font-semibold uppercase tracking-wide text-muted">Interests</p>
                              <p className="text-sm">{r.interests || 'Not provided'}</p>
                              <p className="mt-3 text-xs text-muted">Applied {formatDate(r.created_at)}</p>
                              {r.has_cv && (
                                <button type="button" onClick={() => openPdf(() => api.applicantCv(r.application_id), (m) => toast(m, 'error'))}
                                  className="mr-4 mt-2 inline-block text-sm font-semibold text-brand-700 hover:underline">
                                  Open CV (PDF) ↗
                                </button>
                              )}
                              {r.portfolio_slug && (
                                <a href={`/p/${r.portfolio_slug}`} target="_blank" rel="noreferrer" className="mt-2 inline-block text-sm font-semibold text-brand-700 hover:underline">
                                  Open portfolio ↗
                                </a>
                              )}
                            </td>
                          </tr>
                        )}
                      </Fragment>
                    )
                  })}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}

      {inviting && (
        <Modal title={`Invite ${inviting.full_name} to an interview`} onClose={() => setInviting(null)}>
          <InterviewForm
            submitLabel="Send invitation"
            onCancel={() => setInviting(null)}
            onSubmit={async (body) => {
              await api.invite(inviting.application_id, body)
              toast(`Invitation sent to ${inviting.full_name}`)
              setInviting(null)
              applicants.reload()
            }}
          />
        </Modal>
      )}
    </>
  )
}

function Fact({ children }: { children: React.ReactNode }) {
  return <span className="rounded-full bg-slate-100 px-2 py-0.5 font-medium text-slate-700">{children}</span>
}

/** FR-39: skills with a minimum level, compatibility, university, graduation year, portfolio and experience. */
function FilterBar({ filters, requiredSkills, activeCount, update }: {
  filters: ApplicantFilters
  requiredSkills: { skill_id: number; name: string }[]
  activeCount: number
  update: (changes: Record<string, string | string[] | null>) => void
}) {
  const [open, setOpen] = useState(activeCount > 0)
  const [skill, setSkill] = useState('')
  const [level, setLevel] = useState('1')
  const [uni, setUni] = useState(filters.university ?? '')
  const skillFilters = (filters.skill ?? []).map((v) => {
    const [id, lvl = '1'] = v.split(':')
    return { raw: v, id: Number(id), level: Number(lvl), name: requiredSkills.find((s) => s.skill_id === Number(id))?.name ?? `Skill ${id}` }
  })
  const unused = requiredSkills.filter((s) => !skillFilters.some((f) => f.id === s.skill_id))

  // University: wait until typing stops before filtering.
  useEffect(() => {
    if (uni === (filters.university ?? '')) return
    const t = setTimeout(() => update({ university: uni.trim() || null }), 350)
    return () => clearTimeout(t)
  }, [uni]) // eslint-disable-line react-hooks/exhaustive-deps

  const year = new Date().getFullYear()
  const years = Array.from({ length: 9 }, (_, i) => year - 3 + i)
  const label = 'flex flex-col gap-1 text-xs font-semibold uppercase tracking-wide text-muted'

  return (
    <section className="mb-4 rounded-xl border border-line bg-white">
      <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
        <button type="button" className="flex items-center gap-2 text-sm font-semibold" aria-expanded={open} onClick={() => setOpen((o) => !o)}>
          <span aria-hidden className={`inline-block transition-transform ${open ? 'rotate-90' : ''}`}>▸</span>
          Filters
          {activeCount > 0 && <span className="rounded-full bg-brand-600 px-2 py-0.5 text-xs text-white">{activeCount}</span>}
        </button>
        <div className="flex items-center gap-3">
          <label className="flex items-center gap-2 text-sm">
            <span className="text-muted">Sort by</span>
            <Select className="!w-44" value={filters.sort} onChange={(e) => update({ sort: e.target.value === 'score' ? null : e.target.value })}>
              <option value="score">Best match</option>
              <option value="recent">Newest application</option>
              <option value="name">Name</option>
              <option value="graduation">Graduation year</option>
            </Select>
          </label>
          {activeCount > 0 && (
            <button type="button" className="text-sm font-semibold text-brand-700 hover:underline" onClick={() => { setUni(''); update(Object.fromEntries(FILTER_KEYS.filter((k) => k !== 'sort').map((k) => [k, null]))) }}>
              Clear all
            </button>
          )}
        </div>
      </div>
      {open && (
        <div className="grid gap-4 border-t border-line px-4 py-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="sm:col-span-2">
            <span className={label}>Has skill at level</span>
            <div className="mt-1 flex gap-2">
              <Select aria-label="Skill" value={skill} onChange={(e) => setSkill(e.target.value)} disabled={unused.length === 0}>
                <option value="">{unused.length ? 'Choose a required skill' : 'All skills added'}</option>
                {unused.map((s) => <option key={s.skill_id} value={s.skill_id}>{s.name}</option>)}
              </Select>
              <Select aria-label="Minimum level" className="!w-36 shrink-0" value={level} onChange={(e) => setLevel(e.target.value)}>
                {[1, 2, 3, 4].map((n) => <option key={n} value={n}>{LEVEL_NAME[n]}+</option>)}
              </Select>
              <Button type="button" variant="secondary" disabled={!skill} onClick={() => { update({ skill: [...(filters.skill ?? []), `${skill}:${level}`] }); setSkill(''); setLevel('1') }}>
                Add
              </Button>
            </div>
            {skillFilters.length > 0 && (
              <div className="mt-2 flex flex-wrap gap-1.5">
                {skillFilters.map((f) => (
                  <span key={f.raw} className="inline-flex items-center gap-1 rounded-full bg-brand-50 px-2.5 py-0.5 text-xs font-medium text-brand-800 ring-1 ring-brand-200">
                    {f.name} · {LEVEL_NAME[f.level]}+
                    <button type="button" aria-label={`Remove ${f.name} filter`} className="ml-0.5 hover:text-ink" onClick={() => update({ skill: (filters.skill ?? []).filter((x) => x !== f.raw) })}>✕</button>
                  </span>
                ))}
              </div>
            )}
          </div>
          <label className={label}>
            Minimum match
            <Select value={filters.min_score ?? ''} onChange={(e) => update({ min_score: e.target.value })}>
              <option value="">Any</option>
              {[25, 50, 75, 90].map((n) => <option key={n} value={n}>{n}% or more</option>)}
            </Select>
          </label>
          <label className={label}>
            Status
            <Select value={filters.status ?? ''} onChange={(e) => update({ status: e.target.value })}>
              <option value="">Any</option>
              {STATUSES.map((s) => <option key={s} value={s}>{APPLICATION_LABEL[s]}</option>)}
            </Select>
          </label>
          <label className={label}>
            University
            <Input value={uni} onChange={(e) => setUni(e.target.value)} placeholder="e.g. Cairo" />
          </label>
          <div className={label}>
            Graduation year
            <div className="flex items-center gap-2">
              <Select aria-label="Graduating from" value={filters.grad_from ?? ''} onChange={(e) => update({ grad_from: e.target.value })}>
                <option value="">From</option>
                {years.map((y) => <option key={y} value={y}>{y}</option>)}
              </Select>
              <span className="normal-case text-muted">to</span>
              <Select aria-label="Graduating until" value={filters.grad_to ?? ''} onChange={(e) => update({ grad_to: e.target.value })}>
                <option value="">To</option>
                {years.map((y) => <option key={y} value={y}>{y}</option>)}
              </Select>
            </div>
          </div>
          <label className={label}>
            Portfolio projects
            <Select value={filters.min_projects ?? ''} onChange={(e) => update({ min_projects: e.target.value })}>
              <option value="">Any</option>
              {[1, 2, 3].map((n) => <option key={n} value={n}>{n} or more</option>)}
            </Select>
          </label>
          <label className={label}>
            Experience
            <Select value={filters.has_experience === null ? '' : String(filters.has_experience)} onChange={(e) => update({ has_experience: e.target.value })}>
              <option value="">Any</option>
              <option value="true">Has experience</option>
              <option value="false">No experience yet</option>
            </Select>
          </label>
        </div>
      )}
    </section>
  )
}
