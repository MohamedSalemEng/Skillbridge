import { Fragment, useEffect, useState, type FormEvent } from 'react'
import { useSearchParams } from 'react-router-dom'
import { ApiError, api, type Cv, type CvSection } from '../../api'
import CvDocument from '../../components/CvDocument'
import { useToast } from '../../components/toast'
import { OwnCvCard, PdfFrame, openPdf } from '../../components/CvUpload'
import { Stars } from '../../components/Stars'
import { Button, Card, ErrorBox, Field, Input, PageHeader, Spinner, Textarea, formatDate, useLoad } from '../../components/ui'

type FieldDef = { key: string; label: string; type?: 'text' | 'date' | 'textarea' | 'url'; required?: boolean; hint?: string }

const SECTIONS: { id: CvSection; title: string; empty: string; fields: FieldDef[]; heading: (x: Record<string, any>) => string; sub: (x: Record<string, any>) => string }[] = [
  {
    id: 'experience', title: 'Experience', empty: 'Internships, part-time jobs, teaching or volunteering.',
    fields: [
      { key: 'role', label: 'Role', required: true },
      { key: 'organization', label: 'Organization', required: true },
      { key: 'start_date', label: 'Start date', type: 'date', required: true },
      { key: 'end_date', label: 'End date', type: 'date', hint: 'Leave empty if ongoing' },
      { key: 'description', label: 'What you did', type: 'textarea' },
    ],
    heading: (x) => `${x.role} · ${x.organization}`,
    sub: (x) => `${formatDate(x.start_date)} – ${x.end_date ? formatDate(x.end_date) : 'Present'}`,
  },
  {
    id: 'projects', title: 'Projects', empty: 'Course, personal or roadmap projects that show your skills.',
    fields: [
      { key: 'title', label: 'Title', required: true },
      { key: 'description', label: 'Description', type: 'textarea', required: true },
      { key: 'skills_used', label: 'Skills used', hint: 'For example: Python, FastAPI, PostgreSQL' },
      { key: 'link', label: 'Link', type: 'url', hint: 'GitHub, demo or video, starting with https://' },
      { key: 'start_date', label: 'Start date', type: 'date' },
      { key: 'end_date', label: 'End date', type: 'date' },
    ],
    heading: (x) => x.title,
    sub: (x) => x.skills_used ?? '',
  },
  {
    id: 'certificates', title: 'Certificates', empty: 'Courses and certifications with the issuer.',
    fields: [
      { key: 'name', label: 'Name', required: true },
      { key: 'issuer', label: 'Issued by', required: true },
      { key: 'issued_on', label: 'Date', type: 'date' },
      { key: 'link', label: 'Credential link', type: 'url' },
    ],
    heading: (x) => x.name,
    sub: (x) => [x.issuer, x.issued_on ? formatDate(x.issued_on) : ''].filter(Boolean).join(' · '),
  },
]

/** UC-34 to UC-36: portfolio items, CV with PDF export, public portfolio link. */
export default function CvBuilder() {
  const { data, error, loading, reload, setData } = useLoad(() => api.myCv(), [])
  const [params, setParams] = useSearchParams()
  const view = params.get('view') === 'preview' ? 'preview' : 'edit'
  const [shown, setShown] = useState<'built' | 'uploaded' | null>(null)
  const toast = useToast()
  if (loading) return <Spinner label="Loading your CV" />
  if (error || !data) return <ErrorBox error={error} onRetry={reload} />

  // With an uploaded PDF and nothing added in Edit, the preview shows the PDF; the student can switch.
  const hasItems = data.projects.length + data.certificates.length + data.experience.length > 0
  const preview = data.uploaded_cv ? (shown ?? (hasItems ? 'built' : 'uploaded')) : 'built'
  const showingPdf = view === 'preview' && preview === 'uploaded'
  const download = () => (showingPdf ? openPdf(api.myCvFile, (m) => toast(m, 'error')) : window.print())

  return (
    <>
      <div className="print:hidden">
        <PageHeader
          title="CV & portfolio"
          subtitle="Your CV is generated from your profile, skills and the items below."
          action={<Button onClick={download}>{showingPdf ? 'Open my PDF' : 'Download PDF'}</Button>}
        />
        <div role="tablist" aria-label="CV view" className="mb-5 flex gap-1.5">
          {(['edit', 'preview'] as const).map((v) => (
            <button key={v} role="tab" aria-selected={view === v} onClick={() => setParams(v === 'edit' ? {} : { view: v })}
              className={`rounded-full px-3.5 py-1.5 text-sm font-semibold ${view === v ? 'bg-brand-600 text-white' : 'bg-white text-muted ring-1 ring-line hover:text-ink'}`}>
              {v === 'edit' ? 'Edit' : 'Preview'}
            </button>
          ))}
        </div>
      </div>

      {view === 'edit' && (
        <div className="grid gap-4 print:hidden lg:grid-cols-[1fr_320px]">
          <div className="space-y-4">
            {SECTIONS.map((s) => <ItemSection key={s.id} def={s} items={(data as any)[s.id]} onSaved={reload} />)}
          </div>
          <div className="space-y-4">
            <PublicLink cv={data} onChange={setData} />
            <EmployerFeedback onChange={() => api.myCv().then(setData)} />
            <OwnCvCard cv={data.uploaded_cv} onChange={(cv) => { setData({ ...data, uploaded_cv: cv }); setShown(null) }} />
          </div>
        </div>
      )}

      {view === 'preview' && data.uploaded_cv && (
        <div className="mb-4 flex flex-wrap items-center gap-3 print:hidden">
          <div role="radiogroup" aria-label="CV to preview" className="inline-flex rounded-lg border border-line bg-white p-0.5">
            {([['uploaded', 'My uploaded PDF'], ['built', 'CV built here']] as const).map(([v, label]) => (
              <button key={v} role="radio" aria-checked={preview === v} onClick={() => setShown(v)}
                className={`rounded-md px-3 py-1.5 text-sm font-medium ${preview === v ? 'bg-brand-600 text-white' : 'text-muted hover:text-ink'}`}>
                {label}
              </button>
            ))}
          </div>
          <span className="text-xs text-muted">
            {preview === 'uploaded' ? `${data.uploaded_cv.filename}${hasItems ? '' : ' · shown because nothing has been added in Edit yet'}` : 'Built from your profile, skills and the items in Edit'}
          </span>
        </div>
      )}
      {showingPdf && <PdfFrame load={api.myCvFile} title={`Your uploaded CV: ${data.uploaded_cv!.filename}`} version={data.uploaded_cv!.uploaded_at} />}

      {/* The built CV is always rendered (hidden when not shown) so "Download PDF" prints it from either view. */}
      <div className={view === 'preview' && !showingPdf ? '' : 'hidden print:block'}>
        <CvDocument cv={data} />
        <p className="mt-3 text-center text-xs text-muted print:hidden">In the print window choose "Save as PDF" as the destination.</p>
      </div>
    </>
  )
}

function ItemSection({ def, items, onSaved }: { def: (typeof SECTIONS)[number]; items: Record<string, any>[]; onSaved: () => void }) {
  const toast = useToast()
  const [editing, setEditing] = useState<Record<string, any> | null>(null)
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [saving, setSaving] = useState(false)

  const blank = Object.fromEntries(def.fields.map((f) => [f.key, '']))
  async function save(e: FormEvent) {
    e.preventDefault()
    const found: Record<string, string> = {}
    for (const f of def.fields) if (f.required && !String(editing![f.key] ?? '').trim()) found[f.key] = `${f.label} is required`
    setErrors(found)
    if (Object.keys(found).length) return
    const body = Object.fromEntries(def.fields.map((f) => [f.key, String(editing![f.key] ?? '').trim() || null]))
    setSaving(true)
    try {
      if (editing!.id) await api.editCvItem(def.id, editing!.id, body)
      else await api.addCvItem(def.id, body)
      setEditing(null)
      onSaved()
    } catch (err) {
      if (err instanceof ApiError && Object.keys(err.fieldErrors).length) {
        const fe = { ...err.fieldErrors }
        if (fe.request) { fe.end_date = fe.request; delete fe.request }
        setErrors(fe)
      } else toast(err instanceof ApiError ? err.message : 'Could not save.', 'error')
    } finally {
      setSaving(false)
    }
  }
  async function remove(id: number) {
    await api.deleteCvItem(def.id, id)
    onSaved()
  }

  return (
    <Card>
      <div className="flex items-center justify-between gap-2">
        <h2 className="font-semibold">{def.title}</h2>
        {!editing && <Button variant="secondary" onClick={() => { setErrors({}); setEditing(blank) }}>+ Add</Button>}
      </div>
      {items.length === 0 && !editing && <p className="mt-1 text-sm text-muted">{def.empty}</p>}
      <ul className="mt-2 divide-y divide-line">
        {items.map((x) => (
          <li key={x.id} className="flex items-start justify-between gap-3 py-2.5 text-sm">
            <span className="min-w-0">
              <span className="block font-medium">{def.heading(x)}</span>
              <span className="block truncate text-xs text-muted">{def.sub(x)}</span>
            </span>
            <span className="flex shrink-0 gap-3 text-xs font-semibold">
              <button onClick={() => { setErrors({}); setEditing(Object.fromEntries(Object.entries(x).map(([k, v]) => [k, v ?? '']))) }} className="text-brand-700 hover:underline">Edit</button>
              <button onClick={() => remove(x.id)} className="text-red-700 hover:underline" aria-label={`Delete ${def.heading(x)}`}>Delete</button>
            </span>
          </li>
        ))}
      </ul>
      {editing && (
        <form onSubmit={save} noValidate className="mt-3 grid gap-3 rounded-lg bg-canvas p-4 sm:grid-cols-2">
          {def.fields.map((f) => (
            <div key={f.key} className={f.type === 'textarea' ? 'sm:col-span-2' : ''}>
              <Field label={f.label + (f.required ? '' : ' (optional)')} error={errors[f.key]} hint={f.hint}>
                {f.type === 'textarea' ? (
                  <Textarea rows={3} value={editing[f.key]} onChange={(e) => setEditing({ ...editing, [f.key]: e.target.value })} />
                ) : (
                  <Input type={f.type === 'date' ? 'date' : f.type === 'url' ? 'url' : 'text'} value={editing[f.key]} onChange={(e) => setEditing({ ...editing, [f.key]: e.target.value })} />
                )}
              </Field>
            </div>
          ))}
          <div className="flex gap-2 sm:col-span-2">
            <Button type="submit" disabled={saving}>{saving ? 'Saving…' : 'Save'}</Button>
            <Button type="button" variant="secondary" onClick={() => setEditing(null)}>Cancel</Button>
          </div>
        </form>
      )}
    </Card>
  )
}

function PublicLink({ cv, onChange }: { cv: Cv; onChange: (cv: Cv) => void }) {
  const toast = useToast()
  const url = cv.portfolio_slug ? `${window.location.origin}/p/${cv.portfolio_slug}` : ''
  async function toggle() {
    onChange(await api.setPortfolioPublic(!cv.portfolio_public))
  }
  async function copy() {
    try {
      await navigator.clipboard.writeText(url)
      toast('Link copied.')
    } catch {
      toast('Copy the link from the box.', 'error')
    }
  }
  return (
    <Card className="h-fit">
      <h2 className="font-semibold">Public portfolio link</h2>
      <p className="mt-1 text-sm text-muted">Anyone with the link can see your CV, without your email address. Off until you turn it on.</p>
      <label className="mt-3 flex items-center gap-3 text-sm font-medium">
        <input type="checkbox" role="switch" checked={cv.portfolio_public} onChange={toggle} className="size-4 accent-brand-600" />
        {cv.portfolio_public ? 'On: the link works' : 'Off: the link does not work'}
      </label>
      {cv.portfolio_public && url && (
        <div className="mt-3 space-y-2">
          <Input readOnly value={url} aria-label="Public portfolio link" onFocus={(e) => e.target.select()} />
          <div className="flex gap-2">
            <Button variant="secondary" onClick={copy}>Copy link</Button>
            <a href={url} target="_blank" rel="noreferrer" className="self-center text-sm font-semibold text-brand-700 hover:underline">Open</a>
          </div>
        </div>
      )}
    </Card>
  )
}

/** FR-45, UC-44: feedback from employers is private until the student chooses to show it. */
function EmployerFeedback({ onChange }: { onChange: () => void }) {
  const toast = useToast()
  const { data, setData } = useLoad(() => api.myFeedback(), [])
  const [open, setOpen] = useState<number | null>(null)
  useEffect(() => {
    if (window.location.hash === '#feedback') document.getElementById('feedback')?.scrollIntoView({ block: 'start' })
  }, [data])
  if (!data) return null

  async function toggle(id: number, visible: boolean) {
    try {
      const f = await api.setFeedbackVisible(id, visible)
      setData(data!.map((x) => (x.id === id ? f : x)))
      toast(visible ? 'Shown on your CV and portfolio, and to employers you apply to.' : 'Hidden again.')
      onChange()
    } catch (err) {
      toast(err instanceof ApiError ? err.message : 'Could not update.', 'error')
    }
  }

  return (
    <Card className="h-fit scroll-mt-24" >
      <h2 id="feedback" className="scroll-mt-24 font-semibold">Employer feedback</h2>
      <p className="mt-1 text-sm text-muted">Private to you. Show the feedback you are proud of on your CV, portfolio and applications.</p>
      {data.length === 0 ? (
        <p className="mt-3 text-sm text-muted">When an employer rates your work after a placement ends, it appears here.</p>
      ) : (
        <ul className="mt-3 divide-y divide-line">
          {data.map((f) => (
            <li key={f.id} className="py-3 first:pt-0 last:pb-0">
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <p className="text-sm font-medium">{f.company_name}</p>
                  <p className="text-xs text-muted">{f.opportunity_title}</p>
                </div>
                <Stars value={f.rating} />
              </div>
              <p className="mt-1.5 text-sm">“{f.strengths}”</p>
              {open === f.id && (
                <dl className="mt-2 grid grid-cols-[1fr_auto] gap-x-3 gap-y-0.5 text-xs">
                  {([['Technical skills', f.technical], ['Communication', f.communication], ['Teamwork', f.teamwork], ['Reliability', f.reliability]] as const).map(([k, v]) => (
                    <Fragment key={k}><dt className="text-muted">{k}</dt><dd><Stars value={v} /></dd></Fragment>
                  ))}
                  <dt className="text-muted">Would hire again</dt><dd className="font-medium">{f.would_rehire ? 'Yes' : 'No'}</dd>
                  {f.improvements && <><dt className="col-span-2 mt-1 text-muted">To improve</dt><dd className="col-span-2">{f.improvements}</dd></>}
                </dl>
              )}
              <div className="mt-2 flex items-center justify-between gap-2">
                <label className="flex items-center gap-2 text-sm font-medium">
                  <input type="checkbox" role="switch" aria-label={`Show feedback from ${f.company_name}`} checked={f.visible} onChange={() => toggle(f.id, !f.visible)} className="size-4 accent-brand-600" />
                  {f.visible ? 'Shown' : 'Hidden'}
                </label>
                <button type="button" className="text-xs font-semibold text-brand-700 hover:underline" aria-expanded={open === f.id} onClick={() => setOpen(open === f.id ? null : f.id)}>
                  {open === f.id ? 'Less' : 'Details'}
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </Card>
  )
}
