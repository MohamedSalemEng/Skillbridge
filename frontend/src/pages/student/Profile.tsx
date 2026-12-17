import { useEffect, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { ApiError, LEVEL_NAME, api, type Skill, type StudentSkill } from '../../api'
import { useToast } from '../../components/toast'
import { CvUpload } from '../../components/CvUpload'
import { Button, Card, ErrorBox, Field, Input, PageHeader, Select, Spinner, Textarea, useLoad } from '../../components/ui'

/** Skills manager (UC-07): search the shared list, add, remove. */
function SkillsManager({ skills, onChange }: { skills: StudentSkill[]; onChange: (s: StudentSkill[]) => void }) {
  const [level, setLevel] = useState(2)
  const toast = useToast()
  const [text, setText] = useState('')
  const [found, setFound] = useState<Skill[]>([])
  const [searched, setSearched] = useState(false)

  useEffect(() => {
    if (!text.trim()) {
      setFound([])
      setSearched(false)
      return
    }
    const handle = setTimeout(() => {
      api.skills(text.trim()).then((r) => {
        setFound(r)
        setSearched(true)
      }, () => {})
    }, 250)
    return () => clearTimeout(handle)
  }, [text])

  const owned = new Set(skills.map((s) => s.id))
  async function add(skill: Skill) {
    try {
      onChange(await api.addSkill(skill.id, level))
      setText('')
    } catch (err) {
      toast(err instanceof ApiError ? err.message : 'Could not add the skill.', 'error')
    }
  }
  async function remove(skill: StudentSkill) {
    try {
      onChange(await api.removeSkill(skill.id))
    } catch (err) {
      toast(err instanceof ApiError ? err.message : 'Could not remove the skill.', 'error')
    }
  }

  return (
    <Card>
      <h2 className="font-semibold">Skills</h2>
      <p className="mt-1 text-sm text-muted">
        Choose from the shared skill list with your level. Matching uses these skills and levels.{' '}
        <Link to="/student/growth" className="font-semibold text-brand-700 hover:underline">Change levels and set goals in My growth</Link>
      </p>
      <div className="mt-3 flex flex-wrap gap-2" aria-label="Your skills">
        {skills.length === 0 && <span className="text-sm text-muted">No skills added yet.</span>}
        {skills.map((s) => (
          <span key={s.id} className="inline-flex items-center gap-1 rounded-full bg-brand-50 py-1 pl-3 pr-1.5 text-sm font-medium text-brand-900 ring-1 ring-brand-200">
            {s.name}
            <span className="text-xs font-normal text-brand-700">· {LEVEL_NAME[s.level]}</span>
            <button aria-label={`Remove ${s.name}`} onClick={() => remove(s)} className="grid size-5 place-items-center rounded-full hover:bg-brand-200">
              ×
            </button>
          </span>
        ))}
      </div>
      <div className="mt-4 flex flex-wrap gap-2">
        <Input aria-label="Search skills" placeholder="Search skills, for example Python" value={text} onChange={(e) => setText(e.target.value)} className="min-w-0 flex-1" />
        <div className="w-40 shrink-0">
          <Select aria-label="Your level in the skill you add" value={level} onChange={(e) => setLevel(Number(e.target.value))}>
            {[1, 2, 3, 4].map((l) => <option key={l} value={l}>{LEVEL_NAME[l]}</option>)}
          </Select>
        </div>
      </div>
      <div>
        {searched && (
          <ul className="mt-2 max-h-56 overflow-auto rounded-lg border border-line">
            {found.length === 0 && <li className="px-3 py-2 text-sm text-muted">No skills found.</li>}
            {found.map((s) => (
              <li key={s.id} className="flex items-center justify-between border-b border-line px-3 py-1.5 last:border-0">
                <span className="text-sm">{s.name}</span>
                {owned.has(s.id) ? (
                  <span className="text-xs text-muted">Added</span>
                ) : (
                  <Button variant="ghost" onClick={() => add(s)} aria-label={`Add ${s.name}`}>
                    Add
                  </Button>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>
    </Card>
  )
}

export default function Profile() {
  const toast = useToast()
  const { data, error, loading, reload, setData } = useLoad(() => api.studentProfile())
  const [form, setForm] = useState({ full_name: '', university: '', major: '', graduation_year: '', career_goals: '', interests: '' })
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (data) {
      setForm({
        full_name: data.full_name,
        university: data.university ?? '',
        major: data.major ?? '',
        graduation_year: data.graduation_year?.toString() ?? '',
        career_goals: data.career_goals ?? '',
        interests: data.interests ?? '',
      })
    }
    // Only when the profile is first loaded or reloaded, not after each skill change.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [loading])

  if (loading) return <Spinner label="Loading your profile" />
  if (error || !data) return <ErrorBox error={error} onRetry={reload} />

  const set = (k: keyof typeof form) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value })

  async function save(e: FormEvent) {
    e.preventDefault()
    const found: Record<string, string> = {}
    if (!form.full_name.trim()) found.full_name = 'Name is required'
    const year = form.graduation_year ? Number(form.graduation_year) : null
    if (year !== null && (!Number.isInteger(year) || year < 2020 || year > 2040)) found.graduation_year = 'Enter a year between 2020 and 2040'
    setErrors(found)
    if (Object.keys(found).length) return

    setSaving(true)
    try {
      const saved = await api.saveStudentProfile({ ...form, graduation_year: year })
      setData(saved)
      toast('Profile saved.')
    } catch (err) {
      if (err instanceof ApiError && Object.keys(err.fieldErrors).length) setErrors(err.fieldErrors)
      else toast(err instanceof ApiError ? err.message : 'Could not save the profile.', 'error')
    } finally {
      setSaving(false)
    }
  }

  // Show the new skill list at once, then refresh the profile so the completeness figure is exact.
  const onSkills = (skills: StudentSkill[]) => {
    setData({ ...data, skills })
    api.studentProfile().then(setData, () => {})
  }

  return (
    <>
      <PageHeader title="My profile" subtitle={`Profile completeness: ${data.completeness}%`} />
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <form onSubmit={save} noValidate className="space-y-4">
            <Field label="Full name" error={errors.full_name}>
              <Input value={form.full_name} onChange={set('full_name')} />
            </Field>
            <Field label="Email">
              <Input value={data.email} disabled />
            </Field>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="University" error={errors.university}>
                <Input value={form.university} onChange={set('university')} />
              </Field>
              <Field label="Major" error={errors.major}>
                <Input value={form.major} onChange={set('major')} />
              </Field>
            </div>
            <Field label="Graduation year" error={errors.graduation_year}>
              <Input inputMode="numeric" value={form.graduation_year} onChange={set('graduation_year')} placeholder="2027" />
            </Field>
            <Field label="Career goals" error={errors.career_goals}>
              <Textarea rows={3} value={form.career_goals} onChange={set('career_goals')} />
            </Field>
            <Field label="Interests" error={errors.interests} hint="Fields or topics you care about">
              <Textarea rows={2} value={form.interests} onChange={set('interests')} />
            </Field>
            <Button type="submit" disabled={saving}>
              {saving ? 'Saving…' : 'Save profile'}
            </Button>
          </form>
        </Card>
        <div className="space-y-4">
          <SkillsManager skills={data.skills} onChange={onSkills} />
          <CvUpload cv={data.cv} onChange={(cv) => setData({ ...data, cv })} />
        </div>
      </div>
    </>
  )
}
