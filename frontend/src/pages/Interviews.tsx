import { useState, type ReactNode } from 'react'
import { ApiError, api, type Interview } from '../api'
import { InterviewBadge, InterviewForm, InterviewHistory, MODE_LABEL } from '../components/hiring'
import { useToast } from '../components/toast'
import { Button, Card, EmptyState, ErrorBox, Field, Modal, PageHeader, Spinner, Textarea, formatDateTime, useLoad } from '../components/ui'

type Viewer = 'student' | 'employer'
type Dialog = { kind: 'times' | 'ask' | 'cancel'; interview: Interview } | null

/** FR-41 to FR-43, UC-40 to UC-42: interview invitations, confirming and rescheduling, and the history. */
export default function Interviews({ viewer }: { viewer: Viewer }) {
  const toast = useToast()
  const { data, error, loading, reload } = useLoad(() => api.interviews())
  const [dialog, setDialog] = useState<Dialog>(null)

  if (loading) return <Spinner label="Loading interviews" />
  if (error || !data) return <ErrorBox error={error} onRetry={reload} />

  async function act(work: () => Promise<unknown>, done: string) {
    try {
      await work()
      toast(done)
      setDialog(null)
      reload()
    } catch (err) {
      toast(err instanceof ApiError ? err.message : 'Something went wrong. Try again.', 'error')
      reload()
    }
  }

  const now = Date.now()
  const upcoming = data
    .filter((i) => i.status === 'confirmed')
    .sort((a, b) => Date.parse(a.scheduled_at!) - Date.parse(b.scheduled_at!))
  const groups: { title: string; hint: string; items: Interview[] }[] =
    viewer === 'student'
      ? [
          { title: 'Choose a time', hint: 'Pick one of the offered times, or ask for others.', items: data.filter((i) => i.status === 'proposed') },
          { title: 'Upcoming', hint: '', items: upcoming },
          { title: 'Waiting for new times', hint: 'The employer will offer other times.', items: data.filter((i) => i.status === 'reschedule_requested') },
          { title: 'Past', hint: '', items: data.filter((i) => i.status === 'completed' || i.status === 'cancelled') },
        ]
      : [
          { title: 'Needs your action', hint: 'The student asked for other times.', items: data.filter((i) => i.status === 'reschedule_requested') },
          { title: 'Upcoming', hint: 'Mark an interview as completed once it has taken place.', items: upcoming },
          { title: 'Waiting for the student', hint: 'The student has not picked a time yet.', items: data.filter((i) => i.status === 'proposed') },
          { title: 'Past', hint: '', items: data.filter((i) => i.status === 'completed' || i.status === 'cancelled') },
        ]

  return (
    <>
      <PageHeader
        title="Interviews"
        subtitle={viewer === 'student' ? 'Invitations from employers, your confirmed times and past interviews.' : 'Invite applicants from the Applicants page. Times show in your local time.'}
      />
      {data.length === 0 ? (
        <EmptyState
          title="No interviews yet"
          text={viewer === 'student' ? 'When an employer invites you to an interview, it appears here.' : 'Open Applicants and press Invite next to an applicant.'}
        />
      ) : (
        <div className="space-y-8">
          {groups.filter((g) => g.items.length).map((g) => (
            <section key={g.title}>
              <h2 className="text-lg font-bold">
                {g.title} <span className="text-sm font-normal text-muted">({g.items.length})</span>
              </h2>
              {g.hint && <p className="text-sm text-muted">{g.hint}</p>}
              <div className="mt-3 grid gap-3 lg:grid-cols-2">
                {g.items.map((i) => (
                  <InterviewCard key={i.id} interview={i} viewer={viewer} now={now} onDialog={setDialog} act={act} />
                ))}
              </div>
            </section>
          ))}
        </div>
      )}

      {dialog?.kind === 'times' && (
        <Modal title={`New times for ${dialog.interview.student_name}`} onClose={() => setDialog(null)}>
          <InterviewForm
            timesOnly
            submitLabel="Send new times"
            onCancel={() => setDialog(null)}
            onSubmit={async (b) => {
              await api.offerNewTimes(dialog.interview.id, b.slots, b.note)
              toast('New times sent')
              setDialog(null)
              reload()
            }}
          />
        </Modal>
      )}
      {dialog?.kind === 'ask' && (
        <MessageDialog
          title="Ask for other times"
          label="Tell the employer which days or hours suit you"
          required
          submit="Send request"
          onClose={() => setDialog(null)}
          onSubmit={(m) => act(() => api.askOtherTimes(dialog.interview.id, m), 'Request sent to the employer')}
        />
      )}
      {dialog?.kind === 'cancel' && (
        <MessageDialog
          title="Cancel this interview?"
          label="Reason (optional)"
          submit="Cancel interview"
          danger
          onClose={() => setDialog(null)}
          onSubmit={(m) => act(() => api.cancelInterview(dialog.interview.id, m || null), 'Interview cancelled')}
        />
      )}
    </>
  )
}

function InterviewCard({ interview: i, viewer, now, onDialog, act }: {
  interview: Interview
  viewer: Viewer
  now: number
  onDialog: (d: Dialog) => void
  act: (work: () => Promise<unknown>, done: string) => void
}) {
  const [slot, setSlot] = useState<number | null>(null)
  const [history, setHistory] = useState(false)
  const other = viewer === 'student' ? i.company_name : i.student_name
  const started = i.scheduled_at ? Date.parse(i.scheduled_at) <= now : false
  const open = i.status === 'proposed' || i.status === 'confirmed' || i.status === 'reschedule_requested'
  const futureSlots = i.slots.filter((s) => Date.parse(s.starts_at) > now)
  const lastAsk = [...i.events].reverse().find((e) => e.action === 'reschedule_requested')

  return (
    <Card className="flex flex-col">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="font-semibold">{i.opportunity_title}</p>
          <p className="text-sm text-muted">{viewer === 'student' ? i.company_name : `with ${i.student_name}`}</p>
        </div>
        <InterviewBadge status={i.status} />
      </div>

      {i.scheduled_at && (
        <p className="mt-3 rounded-lg bg-canvas px-3 py-2 text-sm">
          <span className="font-semibold">{formatDateTime(i.scheduled_at)}</span> · {i.duration_minutes} min
        </p>
      )}
      <dl className="mt-3 grid grid-cols-[6rem_1fr] gap-x-3 gap-y-1 text-sm">
        <dt className="text-muted">Type</dt>
        <dd>{MODE_LABEL[i.mode]}{!i.scheduled_at && ` · ${i.duration_minutes} min`}</dd>
        <dt className="text-muted">{i.mode === 'online' ? 'Link' : i.mode === 'phone' ? 'Phone' : 'Address'}</dt>
        <dd className="min-w-0 break-words">
          {/^https?:\/\//.test(i.location) ? <a href={i.location} target="_blank" rel="noreferrer" className="text-brand-700 hover:underline">{i.location}</a> : i.location}
        </dd>
        {i.note && (<><dt className="text-muted">Note</dt><dd>{i.note}</dd></>)}
      </dl>

      {i.status === 'reschedule_requested' && lastAsk?.detail && (
        <p className="mt-3 rounded-lg bg-orange-50 px-3 py-2 text-sm text-orange-900">
          {viewer === 'employer' ? `${i.student_name} wrote: ` : 'You wrote: '}“{lastAsk.detail}”
        </p>
      )}

      {i.status === 'proposed' && (
        <fieldset className="mt-3">
          <legend className="text-sm font-medium">{viewer === 'student' ? 'Choose a time' : 'Times offered'}</legend>
          <div className="mt-1.5 space-y-1.5">
            {i.slots.map((s) => {
              const past = Date.parse(s.starts_at) <= now
              return viewer === 'student' ? (
                <label key={s.id} className={`flex items-center gap-2 rounded-lg border px-3 py-2 text-sm ${past ? 'border-line text-muted' : slot === s.id ? 'border-brand-500 bg-brand-50' : 'border-line hover:bg-canvas'}`}>
                  <input type="radio" name={`slot-${i.id}`} disabled={past} checked={slot === s.id} onChange={() => setSlot(s.id)} className="accent-brand-600" />
                  {formatDateTime(s.starts_at)}
                  {past && <span className="text-xs">(passed)</span>}
                </label>
              ) : (
                <p key={s.id} className={`text-sm ${past ? 'text-muted line-through' : ''}`}>{formatDateTime(s.starts_at)}</p>
              )
            })}
          </div>
          {viewer === 'student' && futureSlots.length === 0 && <p className="mt-1 text-sm text-muted">All offered times have passed. Ask for other times.</p>}
        </fieldset>
      )}

      <div className="mt-auto flex flex-wrap items-center gap-2 pt-4">
        {viewer === 'student' && i.status === 'proposed' && (
          <Button disabled={!slot} onClick={() => act(() => api.confirmInterview(i.id, slot!), 'Interview confirmed')}>Confirm time</Button>
        )}
        {viewer === 'student' && (i.status === 'proposed' || (i.status === 'confirmed' && !started)) && (
          <Button variant="secondary" onClick={() => onDialog({ kind: 'ask', interview: i })}>
            {i.status === 'confirmed' ? 'Reschedule' : 'Ask for other times'}
          </Button>
        )}
        {viewer === 'employer' && i.status === 'reschedule_requested' && (
          <Button onClick={() => onDialog({ kind: 'times', interview: i })}>Offer new times</Button>
        )}
        {viewer === 'employer' && (i.status === 'proposed' || (i.status === 'confirmed' && !started)) && (
          <Button variant="secondary" onClick={() => onDialog({ kind: 'times', interview: i })}>Change times</Button>
        )}
        {viewer === 'employer' && i.status === 'confirmed' && started && (
          <Button onClick={() => act(() => api.completeInterview(i.id), 'Marked as completed')}>Mark as completed</Button>
        )}
        {open && (
          <Button variant="ghost" className="text-red-700 hover:bg-red-50" onClick={() => onDialog({ kind: 'cancel', interview: i })}>
            Cancel
          </Button>
        )}
        <button type="button" className="ml-auto text-sm font-semibold text-brand-700 hover:underline" aria-expanded={history} onClick={() => setHistory((h) => !h)}>
          {history ? 'Hide history' : `History (${i.events.length})`}
        </button>
      </div>
      {history && (
        <div className="mt-3 border-t border-line pt-3">
          <InterviewHistory interview={i} viewer={viewer} />
        </div>
      )}
      <span className="sr-only">Interview with {other}</span>
    </Card>
  )
}

function MessageDialog({ title, label, submit, required = false, danger = false, onClose, onSubmit }: {
  title: string
  label: string
  submit: string
  required?: boolean
  danger?: boolean
  onClose: () => void
  onSubmit: (message: string) => Promise<void> | void
}): ReactNode {
  const [text, setText] = useState('')
  const [err, setErr] = useState<string>()
  const [busy, setBusy] = useState(false)
  return (
    <Modal title={title} onClose={onClose}>
      <form
        onSubmit={async (e) => {
          e.preventDefault()
          if (required && text.trim().length < 5) return setErr('Write at least 5 characters')
          setBusy(true)
          await onSubmit(text.trim())
          setBusy(false)
        }}
      >
        <Field label={label} error={err} hint="Up to 500 characters">
          <Textarea rows={3} value={text} onChange={(e) => setText(e.target.value)} maxLength={500} autoFocus />
        </Field>
        <div className="mt-4 flex justify-end gap-2">
          <Button type="button" variant="secondary" onClick={onClose}>Back</Button>
          <Button type="submit" variant={danger ? 'danger' : 'primary'} disabled={busy}>{busy ? 'Sending…' : submit}</Button>
        </div>
      </form>
    </Modal>
  )
}
