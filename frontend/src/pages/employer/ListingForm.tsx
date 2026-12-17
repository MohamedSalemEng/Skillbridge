import { useEffect, useState, type FormEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ApiError, api, type Skill } from '../../api'
import { useToast } from '../../components/toast'
import { Button, Card, EmptyState, ErrorBox, Field, Input, PageHeader, Select, Spinner, Textarea, useLoad } from '../../components/ui'

interface PickedSkill {
  skill_id: number
  name: string
  weight: number
  min_level: number
}

const LEVEL_OPTIONS = [
  [1, 'Any level'],
  [2, 'Intermediate+'],
  [3, 'Advanced+'],
  [4, 'Expert'],
] as const

export function validateListing(f: { title: string; location: string; duration: string; deadline: string; positions: string; description: string }, skills: PickedSkill[], today = new Date()) {
  const errors: Record<string, string> = {}
  if (!f.title.trim()) errors.title = 'Title is required'
  if (!f.location.trim()) errors.location = 'Location is required'
  const dur = /^\s*(\d{1,3})\s*(days?|weeks?|months?|years?)\s*$/i.exec(f.duration)
  if (!f.duration.trim()) errors.duration = 'Duration is required'
  else if (!dur) errors.duration = 'Enter a number and a unit, for example "3 months"'
  else if (Number(dur[1]) < 1) errors.duration = 'Duration must be at least 1'
  if (!f.description.trim()) errors.description = 'Description is required'
  const start = new Date(today.getFullYear(), today.getMonth(), today.getDate())
  if (!f.deadline) errors.deadline = 'Deadline is required'
  else if (new Date(f.deadline + 'T00:00:00') <= start) errors.deadline = 'Deadline must be a future date'
  const positions = Number(f.positions)
  if (!Number.isInteger(positions) || positions < 1) errors.positions = 'At least 1 position'
  if (skills.length === 0) errors.skills = 'Add at least one required skill'
  return errors
}

/** Skill picker with an importance weight (1 to 5) for each required skill. */
function SkillPicker({ picked, onChange, error }: { picked: PickedSkill[]; onChange: (s: PickedSkill[]) => void; error?: string }) {
  const [text, setText] = useState('')
  const [found, setFound] = useState<Skill[]>([])
  const [searched, setSearched] = useState(false)

  useEffect(() => {
    if (!text.trim()) {
      setFound([])
      setSearched(false)
      return
    }
    const handle = setTimeout(() => api.skills(text.trim()).then((r) => { setFound(r); setSearched(true) }, () => {}), 250)
    return () => clearTimeout(handle)
  }, [text])

  const have = new Set(picked.map((p) => p.skill_id))
  return (
    <div>
      <p className="mb-1 text-sm font-medium">Required skills</p>
      <p className="mb-2 text-xs text-muted">
        Importance: 1 = nice to have, 5 = essential. Minimum level: students below it get partial credit in the match score.
      </p>
      {picked.length > 0 && (
        <ul className="mb-3 divide-y divide-line rounded-lg border border-line">
          {picked.map((p) => (
            <li key={p.skill_id} className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1.5 px-3 py-2">
              <span className="text-sm font-medium">{p.name}</span>
              <span className="flex items-center gap-2">
                <label className="flex items-center gap-1.5 text-xs text-muted">
                  Importance
                  <Select
                    aria-label={`Importance of ${p.name}`}
                    value={p.weight}
                    onChange={(e) => onChange(picked.map((x) => (x.skill_id === p.skill_id ? { ...x, weight: Number(e.target.value) } : x)))}
                    className="!w-16 py-1"
                  >
                    {[1, 2, 3, 4, 5].map((w) => (
                      <option key={w} value={w}>
                        {w}
                      </option>
                    ))}
                  </Select>
                </label>
                <label className="flex items-center gap-1.5 text-xs text-muted">
                  Level
                  <Select
                    aria-label={`Minimum level of ${p.name}`}
                    value={p.min_level}
                    onChange={(e) => onChange(picked.map((x) => (x.skill_id === p.skill_id ? { ...x, min_level: Number(e.target.value) } : x)))}
                    className="!w-36 py-1"
                  >
                    {LEVEL_OPTIONS.map(([v, label]) => (
                      <option key={v} value={v}>{label}</option>
                    ))}
                  </Select>
                </label>
                <button aria-label={`Remove ${p.name}`} onClick={() => onChange(picked.filter((x) => x.skill_id !== p.skill_id))} type="button" className="grid size-6 place-items-center rounded-full hover:bg-canvas">
                  ×
                </button>
              </span>
            </li>
          ))}
        </ul>
      )}
      <Input aria-label="Search skills" placeholder="Search the skill list, for example SQL" value={text} onChange={(e) => setText(e.target.value)} />
      {searched && (
        <ul className="mt-2 max-h-48 overflow-auto rounded-lg border border-line">
          {found.length === 0 && <li className="px-3 py-2 text-sm text-muted">No skills found.</li>}
          {found.map((s) => (
            <li key={s.id} className="flex items-center justify-between border-b border-line px-3 py-1.5 last:border-0">
              <span className="text-sm">{s.name}</span>
              {have.has(s.id) ? (
                <span className="text-xs text-muted">Added</span>
              ) : (
                <Button type="button" variant="ghost" aria-label={`Add ${s.name}`} onClick={() => { onChange([...picked, { skill_id: s.id, name: s.name, weight: 3, min_level: 1 }]); setText('') }}>
                  Add
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}
      {error && <p role="alert" className="mt-1 text-xs font-medium text-red-700">{error}</p>}
    </div>
  )
}

export default function ListingForm() {
  const { id } = useParams()
  const editing = id !== undefined
  const navigate = useNavigate()
  const toast = useToast()
  const existing = useLoad(() => (editing ? api.myListing(Number(id)) : Promise.resolve(null)), [id])

  const [form, setForm] = useState({ title: '', type: 'internship', location: '', duration: '', deadline: '', positions: '1', description: '' })
  const [picked, setPicked] = useState<PickedSkill[]>([])
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    const l = existing.data
    if (l) {
      setForm({ title: l.title, type: l.type, location: l.location, duration: l.duration, deadline: l.deadline, positions: String(l.positions), description: l.description })
      setPicked(l.skills.map((s) => ({ skill_id: s.skill_id, name: s.name, weight: s.weight, min_level: s.min_level })))
    }
  }, [existing.data])

  if (existing.loading) return <Spinner />
  if (existing.error) return <ErrorBox error={existing.error} onRetry={existing.reload} />
  if (editing && existing.data && existing.data.status !== 'pending_approval') {
    return (
      <EmptyState
        title="This listing can no longer be edited"
        text="Only listings that are waiting for approval can be edited."
        action={<Link to="/employer/listings" className="font-semibold text-brand-700 hover:underline">Back to my listings</Link>}
      />
    )
  }

  const set = (k: keyof typeof form) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value })

  async function submit(e: FormEvent) {
    e.preventDefault()
    const found = validateListing(form, picked)
    setErrors(found)
    if (Object.keys(found).length) return
    const body = { ...form, positions: Number(form.positions), skills: picked.map(({ skill_id, weight, min_level }) => ({ skill_id, weight, min_level })) }
    setSaving(true)
    try {
      const savedId = editing ? Number(id) : (await api.createListing(body)).id
      if (editing) await api.editListing(savedId, body)
      toast(editing ? 'Listing updated. Check the details below.' : 'Submitted for approval. Check the details below.')
      navigate(`/employer/listings/${savedId}`)
    } catch (err) {
      if (err instanceof ApiError && Object.keys(err.fieldErrors).length) {
        const mapped: Record<string, string> = {}
        for (const [k, v] of Object.entries(err.fieldErrors)) mapped[k.startsWith('skills') ? 'skills' : k] = v
        setErrors(mapped)
      } else toast(err instanceof ApiError ? err.message : 'Could not save the listing.', 'error')
    } finally {
      setSaving(false)
    }
  }

  return (
    <>
      <PageHeader title={editing ? 'Edit opportunity' : 'Post an opportunity'} subtitle="New listings are reviewed by an administrator before students can see them." />
      <form onSubmit={submit} noValidate className="grid gap-4 lg:grid-cols-[1.2fr_1fr]">
        <Card className="space-y-4">
          <Field label="Title" error={errors.title}>
            <Input value={form.title} onChange={set('title')} />
          </Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Type" error={errors.type}>
              <Select value={form.type} onChange={set('type')}>
                <option value="internship">Internship</option>
                <option value="project">Project</option>
              </Select>
            </Field>
            <Field label="Number of positions" error={errors.positions}>
              <Input inputMode="numeric" value={form.positions} onChange={set('positions')} />
            </Field>
            <Field label="Location" error={errors.location}>
              <Input value={form.location} onChange={set('location')} placeholder="Cairo, Remote…" />
            </Field>
            <Field label="Duration" error={errors.duration}>
              <Input value={form.duration} onChange={set('duration')} placeholder="3 months" />
            </Field>
          </div>
          <Field label="Application deadline" error={errors.deadline}>
            <Input type="date" value={form.deadline} onChange={set('deadline')} />
          </Field>
          <Field label="Description" error={errors.description}>
            <Textarea rows={6} value={form.description} onChange={set('description')} />
          </Field>
        </Card>
        <div className="space-y-4">
          <Card>
            <SkillPicker picked={picked} onChange={setPicked} error={errors.skills} />
          </Card>
          <div className="flex gap-2">
            <Button type="submit" disabled={saving}>
              {saving ? 'Saving…' : editing ? 'Save changes' : 'Submit for approval'}
            </Button>
            <Button type="button" variant="secondary" onClick={() => navigate(-1)}>
              Cancel
            </Button>
          </div>
        </div>
      </form>
    </>
  )
}
