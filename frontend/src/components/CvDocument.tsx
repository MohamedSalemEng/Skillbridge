import type { Cv } from '../api'

const month = (d: string | null) =>
  d ? new Date(d + 'T00:00:00').toLocaleDateString('en-GB', { month: 'short', year: 'numeric' }) : ''
const range = (a: string | null, b: string | null, ongoing = 'Present') => (a ? `${month(a)} – ${b ? month(b) : ongoing}` : b ? month(b) : '')

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="mt-6 break-inside-avoid-page">
      <h2 className="border-b border-slate-300 pb-1 text-xs font-bold uppercase tracking-[0.12em] text-slate-600">{title}</h2>
      <div className="mt-2.5 space-y-3">{children}</div>
    </section>
  )
}

/** The CV generated from the student's profile (FR-37). Used for the preview, the PDF and the public portfolio. */
export default function CvDocument({ cv, publicView = false }: { cv: Cv; publicView?: boolean }) {
  const education = [cv.major, cv.university].filter(Boolean).join(', ')
  const byLevel = [4, 3, 2, 1]
    .map((lv) => [lv, cv.skills.filter((s) => s.level === lv)] as const)
    .filter(([, list]) => list.length)
  return (
    <article className="mx-auto max-w-[800px] bg-white p-8 text-[13px] leading-relaxed text-slate-800 shadow-sm ring-1 ring-line print:max-w-none print:p-0 print:shadow-none print:ring-0 sm:p-12">
      <header>
        <h1 className="text-3xl font-bold tracking-tight text-slate-900">{cv.full_name}</h1>
        {education && <p className="mt-1 text-sm text-slate-600">{education}{cv.graduation_year ? ` · Class of ${cv.graduation_year}` : ''}</p>}
        {!publicView && cv.email && <p className="text-sm text-slate-600">{cv.email}</p>}
        {cv.summary && <p className="mt-3 text-sm">{cv.summary}</p>}
      </header>

      {byLevel.length > 0 && (
        <Section title="Skills">
          <dl className="grid gap-1.5 sm:grid-cols-[110px_1fr]">
            {byLevel.map(([lv, list]) => (
              <div key={lv} className="contents">
                <dt className="text-xs font-semibold text-slate-500">{list[0].level_name}</dt>
                <dd>{list.map((s) => s.name).join(' · ')}</dd>
              </div>
            ))}
          </dl>
        </Section>
      )}

      {cv.experience.length > 0 && (
        <Section title="Experience">
          {cv.experience.map((e) => (
            <div key={e.id} className="break-inside-avoid">
              <div className="flex flex-wrap justify-between gap-x-4">
                <p className="font-semibold text-slate-900">{e.role} · <span className="font-normal">{e.organization}</span></p>
                <p className="text-xs text-slate-500">{range(e.start_date, e.end_date)}</p>
              </div>
              {e.description && <p className="mt-0.5 whitespace-pre-line">{e.description}</p>}
            </div>
          ))}
        </Section>
      )}

      {cv.projects.length > 0 && (
        <Section title="Projects">
          {cv.projects.map((p) => (
            <div key={p.id} className="break-inside-avoid">
              <div className="flex flex-wrap justify-between gap-x-4">
                <p className="font-semibold text-slate-900">
                  {p.link ? <a href={p.link} className="underline decoration-slate-300 underline-offset-2" target="_blank" rel="noreferrer">{p.title}</a> : p.title}
                </p>
                <p className="text-xs text-slate-500">{range(p.start_date, p.end_date, '')}</p>
              </div>
              <p className="mt-0.5 whitespace-pre-line">{p.description}</p>
              {p.skills_used && <p className="mt-0.5 text-xs text-slate-500">{p.skills_used}</p>}
            </div>
          ))}
        </Section>
      )}

      {cv.certificates.length > 0 && (
        <Section title="Certificates">
          <ul className="space-y-1">
            {cv.certificates.map((c) => (
              <li key={c.id} className="flex flex-wrap justify-between gap-x-4">
                <span>
                  <span className="font-semibold text-slate-900">{c.link ? <a href={c.link} className="underline decoration-slate-300 underline-offset-2" target="_blank" rel="noreferrer">{c.name}</a> : c.name}</span>
                  {' '}· {c.issuer}
                </span>
                <span className="text-xs text-slate-500">{month(c.issued_on)}</span>
              </li>
            ))}
          </ul>
        </Section>
      )}

      {cv.feedback.length > 0 && (
        <Section title="Employer feedback">
          <ul className="space-y-2">
            {cv.feedback.map((f, i) => (
              <li key={i}>
                <p className="flex flex-wrap items-baseline justify-between gap-x-4">
                  <span><span className="font-semibold text-slate-900">{f.company_name}</span> · {f.opportunity_title}</span>
                  <span className="text-xs text-slate-500">
                    <span className="text-amber-500" aria-label={`${f.rating} out of 5`}>{'★'.repeat(f.rating)}</span>
                    <span className="text-slate-300" aria-hidden>{'★'.repeat(5 - f.rating)}</span>
                    {f.would_rehire && ' · would hire again'}
                  </span>
                </p>
                <p className="text-slate-600">“{f.strengths}”</p>
              </li>
            ))}
          </ul>
        </Section>
      )}

      {cv.interests && <Section title="Interests"><p>{cv.interests}</p></Section>}
    </article>
  )
}
