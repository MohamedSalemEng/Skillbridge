import { useState } from 'react'
import { ApiError, type Interview, type InterviewInput, type InterviewMode, type InterviewStatus } from '../api'
import { Button, Field, Input, Select, Textarea, formatDateTime } from './ui'

export const INTERVIEW_LABEL: Record<InterviewStatus, string> = {
  proposed: 'Waiting for a time',
  confirmed: 'Confirmed',
  reschedule_requested: 'Other times asked',
  cancelled: 'Cancelled',
  completed: 'Completed',
}
const INTERVIEW_TONE: Record<InterviewStatus, string> = {
  proposed: 'bg-amber-50 text-amber-800 ring-amber-200',
  confirmed: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  reschedule_requested: 'bg-orange-50 text-orange-800 ring-orange-200',
  cancelled: 'bg-slate-100 text-slate-600 ring-slate-200',
  completed: 'bg-sky-50 text-sky-700 ring-sky-200',
}
export function InterviewBadge({ status }: { status: InterviewStatus }) {
  return <span className={`inline-flex shrink-0 whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-semibold ring-1 ${INTERVIEW_TONE[status]}`}>{INTERVIEW_LABEL[status]}</span>
}

export const MODE_LABEL: Record<InterviewMode, string> = { online: 'Online', in_person: 'In person', phone: 'Phone call' }
const PLACE_LABEL: Record<InterviewMode, string> = { online: 'Meeting link', in_person: 'Address', phone: 'Phone number' }

export function isActive(s: InterviewStatus) {
  return s === 'proposed' || s === 'confirmed' || s === 'reschedule_requested'
}

/** A datetime-local value for "tomorrow at 10:00", in the user's time zone. */
function defaultSlot(daysAhead: number) {
  const d = new Date()
  d.setDate(d.getDate() + daysAhead)
  d.setHours(10, 0, 0, 0)
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`
}

/** Checks one to five slots, all in the future and different; returns ISO strings or an error. */
function checkSlots(values: string[]): { slots?: string[]; error?: string } {
  const filled = values.filter(Boolean)
  if (filled.length === 0) return { error: 'Add at least one time' }
  const times = filled.map((v) => new Date(v))
  if (times.some((t) => isNaN(t.getTime()))) return { error: 'Enter a valid date and time' }
  if (times.some((t) => t.getTime() <= Date.now())) return { error: 'Every time must be in the future' }
  if (new Set(times.map((t) => t.getTime())).size !== times.length) return { error: 'Two times are the same' }
  return { slots: times.map((t) => t.toISOString()) }
}

export function SlotEditor({ values, onChange, error }: { values: string[]; onChange: (v: string[]) => void; error?: string }) {
  return (
    <fieldset>
      <legend className="mb-1 text-sm font-medium">Times the student can choose from</legend>
      <div className="space-y-2">
        {values.map((v, i) => (
          <div key={i} className="flex items-center gap-2">
            <Input type="datetime-local" aria-label={`Time ${i + 1}`} value={v} onChange={(e) => onChange(values.map((x, j) => (j === i ? e.target.value : x)))} />
            {values.length > 1 && (
              <button type="button" aria-label={`Remove time ${i + 1}`} onClick={() => onChange(values.filter((_, j) => j !== i))} className="rounded-lg px-2 py-1 text-muted hover:bg-canvas hover:text-ink">✕</button>
            )}
          </div>
        ))}
      </div>
      {values.length < 5 && (
        <button type="button" onClick={() => onChange([...values, defaultSlot(values.length + 1)])} className="mt-2 text-sm font-semibold text-brand-700 hover:underline">
          + Add another time
        </button>
      )}
      <p className="mt-1 text-xs text-muted">Up to 5 times, in your local time.</p>
      {error && <p role="alert" className="mt-1 text-xs font-medium text-red-700">{error}</p>}
    </fieldset>
  )
}

/** Invitation form (UC-40), also used to offer new times (UC-41) with `timesOnly`. */
export function InterviewForm({ timesOnly = false, onSubmit, onCancel, submitLabel }: {
  timesOnly?: boolean
  onSubmit: (body: InterviewInput) => Promise<void>
  onCancel: () => void
  submitLabel: string
}) {
  const [mode, setMode] = useState<InterviewMode>('online')
  const [location, setLocation] = useState('')
  const [duration, setDuration] = useState(45)
  const [note, setNote] = useState('')
  const [slots, setSlots] = useState([defaultSlot(2), defaultSlot(3)])
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [busy, setBusy] = useState(false)

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    const found: Record<string, string> = {}
    const checked = checkSlots(slots)
    if (checked.error) found.slots = checked.error
    if (!timesOnly && location.trim().length < 3) found.location = `Enter the ${PLACE_LABEL[mode].toLowerCase()}`
    setErrors(found)
    if (Object.keys(found).length) return
    setBusy(true)
    try {
      await onSubmit({ mode, location: location.trim(), duration_minutes: duration, note: note.trim() || null, slots: checked.slots! })
    } catch (err) {
      if (err instanceof ApiError && Object.keys(err.fieldErrors).length) {
        setErrors(Object.fromEntries(Object.entries(err.fieldErrors).map(([k, v]) => [k.split('.')[0], v])))
      } else setErrors({ form: err instanceof ApiError ? err.message : 'Could not send. Try again.' })
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit} className="space-y-4" noValidate>
      {!timesOnly && (
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Type">
            <Select value={mode} onChange={(e) => setMode(e.target.value as InterviewMode)}>
              {Object.entries(MODE_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </Select>
          </Field>
          <Field label="Length">
            <Select value={duration} onChange={(e) => setDuration(Number(e.target.value))}>
              {[15, 30, 45, 60, 90, 120].map((m) => <option key={m} value={m}>{m} minutes</option>)}
            </Select>
          </Field>
          <div className="sm:col-span-2">
            <Field label={PLACE_LABEL[mode]} error={errors.location}>
              <Input value={location} onChange={(e) => setLocation(e.target.value)} maxLength={255}
                placeholder={mode === 'online' ? 'https://meet.google.com/…' : mode === 'phone' ? '+20 …' : 'Office address'} />
            </Field>
          </div>
        </div>
      )}
      <SlotEditor values={slots} onChange={setSlots} error={errors.slots} />
      <Field label={timesOnly ? 'Message to the student (optional)' : 'Note for the student (optional)'} hint="Up to 500 characters">
        <Textarea rows={2} value={note} onChange={(e) => setNote(e.target.value)} maxLength={500} />
      </Field>
      {errors.form && <p role="alert" className="text-sm font-medium text-red-700">{errors.form}</p>}
      <div className="flex justify-end gap-2">
        <Button type="button" variant="secondary" onClick={onCancel}>Cancel</Button>
        <Button type="submit" disabled={busy}>{busy ? 'Sending…' : submitLabel}</Button>
      </div>
    </form>
  )
}

const ACTION_TEXT: Record<string, string> = {
  invited: 'Invitation sent',
  confirmed: 'Time confirmed',
  reschedule_requested: 'Asked for other times',
  new_times: 'New times offered',
  cancelled: 'Cancelled',
  completed: 'Marked as completed',
}

/** FR-43: every step of one interview, oldest first. */
export function InterviewHistory({ interview, viewer }: { interview: Interview; viewer: 'student' | 'employer' }) {
  return (
    <ol className="space-y-2 border-l-2 border-line pl-4">
      {interview.events.map((e, i) => {
        const who = e.actor === viewer ? 'You' : e.actor === 'student' ? interview.student_name : interview.company_name
        const detail = e.action === 'confirmed' && e.detail ? formatDateTime(e.detail) : e.detail
        return (
          <li key={i} className="relative text-sm">
            <span aria-hidden className="absolute -left-[1.4rem] top-1.5 size-2.5 rounded-full border-2 border-white bg-brand-500" />
            <span className="font-medium">{ACTION_TEXT[e.action] ?? e.action}</span> <span className="text-muted">by {who} · {formatDateTime(e.created_at)}</span>
            {detail && <p className="text-muted">{e.action === 'reschedule_requested' || e.action === 'cancelled' ? `“${detail}”` : detail}</p>}
          </li>
        )
      })}
    </ol>
  )
}
