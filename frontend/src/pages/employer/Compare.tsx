import type { ReactNode } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { LEVEL_NAME, api, type CompareCandidate } from '../../api'
import { INTERVIEW_LABEL } from '../../components/hiring'
import { Stars } from '../../components/Stars'
import { EmptyState, ErrorBox, MatchBadge, PageHeader, Spinner, StatusBadge, formatDateTime, useLoad } from '../../components/ui'

/** FR-40, UC-39: two to four applicants side by side against the listing's required skills. */
export default function Compare() {
  const [params, setParams] = useSearchParams()
  const listingId = Number(params.get('listing'))
  const ids = (params.get('ids') ?? '').split(',').map(Number).filter(Boolean)
  const { data, error, loading, reload } = useLoad(
    () => (ids.length >= 2 ? api.compare(listingId, ids) : Promise.resolve(null)),
    [listingId, ids.join(',')],
  )
  const listing = useLoad(() => api.myListing(listingId), [listingId])
  const back = (
    <Link to={`/employer/applicants?listing=${listingId}`} className="text-sm font-medium text-brand-700 hover:underline">
      ← Applicants
    </Link>
  )

  if (ids.length < 2) return <>{back}<div className="mt-4"><EmptyState title="Choose at least two applicants" text="Tick 2 to 4 applicants on the Applicants page, then press Compare." /></div></>
  if (loading) return <Spinner label="Comparing applicants" />
  if (error || !data) return <>{back}<div className="mt-4"><ErrorBox error={error} onRetry={reload} /></div></>

  const cs = data.candidates
  const remove = (id: number) => setParams({ listing: String(listingId), ids: ids.filter((x) => x !== id).join(',') })
  const bestScore = Math.max(...cs.map((c) => c.match.score))

  return (
    <>
      {back}
      <div className="mt-3">
        <PageHeader title="Compare applicants" subtitle={listing.data ? `For ${listing.data.title}. The strongest value in each row is marked.` : undefined} />
      </div>

      <div className="overflow-x-auto rounded-xl border border-line bg-white">
        <table className="w-full min-w-[720px] table-fixed text-left text-sm">
          <colgroup>
            <col className="w-44" />
            {cs.map((c) => <col key={c.application_id} />)}
          </colgroup>
          <thead>
            <tr className="border-b border-line align-top">
              <th className="bg-canvas px-4 py-3 text-xs uppercase tracking-wide text-muted">Applicant</th>
              {cs.map((c) => (
                <th key={c.application_id} className="px-4 py-3">
                  <p className="font-semibold">{c.full_name}</p>
                  <p className="text-xs font-normal text-muted">{[c.university, c.major].filter(Boolean).join(' · ') || 'No academic details'}</p>
                  {cs.length > 2 && (
                    <button className="mt-1 text-xs font-semibold text-brand-700 hover:underline" onClick={() => remove(c.application_id)}>
                      Remove
                    </button>
                  )}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            <Row label="Match">
              {cs.map((c) => (
                <Cell key={c.application_id} best={cs.length > 1 && c.match.score === bestScore && cs.some((o) => o.match.score < bestScore)}>
                  <MatchBadge score={c.match.score} />
                </Cell>
              ))}
            </Row>
            <Row label="Status">{cs.map((c) => <Cell key={c.application_id}><StatusBadge status={c.status} /></Cell>)}</Row>
            <Row label="Graduation">{cs.map((c) => <Cell key={c.application_id}>{c.graduation_year ?? <Muted>Not given</Muted>}</Cell>)}</Row>

            <tr><th colSpan={cs.length + 1} className="bg-canvas px-4 py-2 text-xs uppercase tracking-wide text-muted">Required skills</th></tr>
            {data.required.map((r) => {
              const levels = cs.map((c) => c.levels[String(r.skill_id)] ?? 0)
              const top = Math.max(...levels)
              return (
                <Row key={r.skill_id} label={<>{r.name}<span className="block text-xs font-normal text-muted">needs {LEVEL_NAME[r.min_level]} · weight {r.weight}</span></>}>
                  {cs.map((c, i) => (
                    <Cell key={c.application_id} best={top > 0 && levels[i] === top && levels.some((l) => l < top)}>
                      <LevelCell level={c.levels[String(r.skill_id)] ?? null} min={r.min_level} />
                    </Cell>
                  ))}
                </Row>
              )
            })}
            <Row label="Other skills">
              {cs.map((c) => <Cell key={c.application_id}>{c.other_skills.length ? c.other_skills.join(', ') : <Muted>None</Muted>}</Cell>)}
            </Row>

            <tr><th colSpan={cs.length + 1} className="bg-canvas px-4 py-2 text-xs uppercase tracking-wide text-muted">Background</th></tr>
            <CountRow label="Projects" cs={cs} get={(c) => c.projects} />
            <CountRow label="Experience" cs={cs} get={(c) => c.experience} />
            <CountRow label="Certificates" cs={cs} get={(c) => c.certificates} />
            <Row label={<>Past employers<span className="block text-xs font-normal text-muted">shown by the student</span></>}>
              {cs.map((c) => (
                <Cell key={c.application_id}>
                  {c.feedback.length ? (
                    <ul className="space-y-2">
                      {c.feedback.map((f, i) => (
                        <li key={i}>
                          <Stars value={f.rating} /> <span className="text-xs text-muted">{f.company_name}{f.would_rehire ? ' · would hire again' : ''}</span>
                          <p className="text-xs text-muted">“{f.strengths}”</p>
                        </li>
                      ))}
                    </ul>
                  ) : <Muted>None shown</Muted>}
                </Cell>
              ))}
            </Row>
            <Row label="Interview">
              {cs.map((c) => (
                <Cell key={c.application_id}>
                  {c.interview ? (
                    <>
                      {INTERVIEW_LABEL[c.interview.status]}
                      {c.interview.scheduled_at && <span className="block text-xs text-muted">{formatDateTime(c.interview.scheduled_at)}</span>}
                    </>
                  ) : <Muted>Not invited</Muted>}
                </Cell>
              ))}
            </Row>
          </tbody>
        </table>
      </div>
    </>
  )
}

function Row({ label, children }: { label: ReactNode; children: ReactNode }) {
  return (
    <tr className="align-top">
      <th scope="row" className="bg-canvas/60 px-4 py-3 font-medium">{label}</th>
      {children}
    </tr>
  )
}

function Cell({ children, best = false }: { children: ReactNode; best?: boolean }) {
  return (
    <td className={`px-4 py-3 ${best ? 'bg-emerald-50/70' : ''}`}>
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">{children}</div>
        {best && <span className="shrink-0 text-xs font-semibold text-emerald-700" title="Strongest in this row">▲ Best</span>}
      </div>
    </td>
  )
}

const Muted = ({ children }: { children: ReactNode }) => <span className="text-muted">{children}</span>

function LevelCell({ level, min }: { level: number | null; min: number }) {
  if (!level) return <span className="font-medium text-red-700">✕ Missing</span>
  const meets = level >= min
  return (
    <span className={`font-medium ${meets ? 'text-emerald-700' : 'text-amber-700'}`}>
      {meets ? '✓' : '◐'} {LEVEL_NAME[level]}
      <span className="mt-1 flex gap-0.5" aria-hidden>
        {[1, 2, 3, 4].map((n) => <span key={n} className={`h-1 w-5 rounded-full ${n <= level ? (meets ? 'bg-emerald-500' : 'bg-amber-500') : 'bg-slate-200'}`} />)}
      </span>
    </span>
  )
}

function CountRow({ label, cs, get }: { label: string; cs: CompareCandidate[]; get: (c: CompareCandidate) => { title: string; detail: string | null }[] }) {
  const counts = cs.map((c) => get(c).length)
  const top = Math.max(...counts)
  return (
    <Row label={label}>
      {cs.map((c, i) => {
        const items = get(c)
        return (
          <Cell key={c.application_id} best={top > 0 && counts[i] === top && counts.some((n) => n < top)}>
            {items.length ? (
              <ul className="space-y-1">
                {items.map((it, j) => (
                  <li key={j}>
                    {it.title}
                    {it.detail && <span className="block text-xs text-muted">{it.detail}</span>}
                  </li>
                ))}
              </ul>
            ) : <Muted>None</Muted>}
          </Cell>
        )
      })}
    </Row>
  )
}
