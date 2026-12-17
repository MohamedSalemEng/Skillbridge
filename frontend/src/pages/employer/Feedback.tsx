import { useState } from 'react'
import { ApiError, api, type Placement } from '../../api'
import { StarInput, Stars } from '../../components/Stars'
import { useToast } from '../../components/toast'
import { Button, Card, EmptyState, ErrorBox, Field, Modal, PageHeader, Spinner, Textarea, TYPE_LABEL, formatDate, useLoad } from '../../components/ui'

const CRITERIA = [
  ['technical', 'Technical skills'],
  ['communication', 'Communication'],
  ['teamwork', 'Teamwork'],
  ['reliability', 'Reliability'],
] as const
type Criterion = (typeof CRITERIA)[number][0]

/** FR-44, UC-43: the employer rates accepted students once their placement has ended. */
export default function EmployerFeedback() {
  const { data, error, loading, reload } = useLoad(() => api.placements())
  const [writing, setWriting] = useState<Placement | null>(null)

  if (loading) return <Spinner label="Loading placements" />
  if (error || !data) return <ErrorBox error={error} onRetry={reload} />

  return (
    <>
      <PageHeader
        title="Performance feedback"
        subtitle="Rate the students you accepted once their placement ends. Only the student sees it, unless they choose to show it on their portfolio."
      />
      {data.length === 0 ? (
        <EmptyState title="No placements yet" text="When you accept an applicant, their placement appears here. Feedback opens when the placement ends." />
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          {data.map((p) => (
            <Card key={p.application_id} className="flex flex-col">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <p className="font-semibold">{p.student_name}</p>
                  <p className="text-sm text-muted">{p.opportunity_title} · {TYPE_LABEL[p.type]}</p>
                </div>
                <StateBadge state={p.state} />
              </div>
              {p.state === 'waiting' && <p className="mt-3 text-sm text-muted">The placement ends on {formatDate(p.ends_on!)}. Feedback opens then.</p>}
              {p.state === 'open' && (
                <>
                  <p className="mt-3 text-sm text-muted">Ended on {formatDate(p.ends_on!)}.</p>
                  <div className="mt-auto pt-4"><Button onClick={() => setWriting(p)}>Give feedback</Button></div>
                </>
              )}
              {p.feedback && (
                <div className="mt-3 space-y-2 text-sm">
                  <p className="flex items-center gap-2"><Stars value={p.feedback.rating} /> <span className="text-muted">{p.feedback.would_rehire ? 'Would hire again' : 'Would not hire again'}</span></p>
                  <p>“{p.feedback.strengths}”</p>
                  <p className="text-xs text-muted">
                    Given {formatDate(p.feedback.created_at)} · {p.feedback.visible ? 'The student shows it on their portfolio' : 'Private to the student'}
                  </p>
                </div>
              )}
            </Card>
          ))}
        </div>
      )}
      {writing && (
        <Modal title={`Feedback for ${writing.student_name}`} wide onClose={() => setWriting(null)}>
          <FeedbackForm placement={writing} onDone={() => { setWriting(null); reload() }} onCancel={() => setWriting(null)} />
        </Modal>
      )}
    </>
  )
}

function StateBadge({ state }: { state: Placement['state'] }) {
  const s = {
    open: ['Ready for feedback', 'bg-amber-50 text-amber-800 ring-amber-200'],
    waiting: ['In progress', 'bg-slate-100 text-slate-600 ring-slate-200'],
    done: ['Feedback given', 'bg-emerald-50 text-emerald-700 ring-emerald-200'],
  }[state]
  return <span className={`shrink-0 rounded-full px-2 py-0.5 text-xs font-semibold ring-1 ${s[1]}`}>{s[0]}</span>
}

function FeedbackForm({ placement, onDone, onCancel }: { placement: Placement; onDone: () => void; onCancel: () => void }) {
  const toast = useToast()
  const [rating, setRating] = useState(0)
  const [scores, setScores] = useState<Record<Criterion, number>>({ technical: 0, communication: 0, teamwork: 0, reliability: 0 })
  const [strengths, setStrengths] = useState('')
  const [improvements, setImprovements] = useState('')
  const [rehire, setRehire] = useState<boolean | null>(null)
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [busy, setBusy] = useState(false)

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    const found: Record<string, string> = {}
    if (!rating) found.rating = 'Choose an overall rating'
    for (const [k, label] of CRITERIA) if (!scores[k]) found[k] = `Rate ${label.toLowerCase()}`
    if (strengths.trim().length < 20) found.strengths = 'Write at least 20 characters'
    if (rehire === null) found.would_rehire = 'Choose yes or no'
    setErrors(found)
    if (Object.keys(found).length) return
    setBusy(true)
    try {
      await api.giveFeedback({
        application_id: placement.application_id, rating, ...scores,
        strengths: strengths.trim(), improvements: improvements.trim() || null, would_rehire: rehire!,
      })
      toast(`Feedback sent to ${placement.student_name}`)
      onDone()
    } catch (err) {
      if (err instanceof ApiError && Object.keys(err.fieldErrors).length) setErrors(err.fieldErrors)
      else toast(err instanceof ApiError ? err.message : 'Could not save the feedback.', 'error')
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit} className="space-y-4" noValidate>
      <p className="text-sm text-muted">{placement.opportunity_title}. The student is told when you send it; it stays private unless they choose to show it.</p>
      <StarInput value={rating} onChange={setRating} error={errors.rating} />
      <div className="grid gap-x-6 gap-y-3 sm:grid-cols-2">
        {CRITERIA.map(([k, label]) => (
          <StarInput key={k} compact label={label} value={scores[k]} onChange={(n) => setScores((s) => ({ ...s, [k]: n }))} error={errors[k]} />
        ))}
      </div>
      <Field label="Strengths" error={errors.strengths} hint={`${strengths.trim().length}/1000, at least 20 characters`}>
        <Textarea rows={3} value={strengths} onChange={(e) => setStrengths(e.target.value)} maxLength={1000} placeholder="What did the student do well?" />
      </Field>
      <Field label="What to improve (optional)" error={errors.improvements}>
        <Textarea rows={2} value={improvements} onChange={(e) => setImprovements(e.target.value)} maxLength={1000} />
      </Field>
      <fieldset>
        <legend className="text-sm font-medium">Would you hire this student again?</legend>
        <div className="mt-1 flex gap-2">
          {[true, false].map((v) => (
            <label key={String(v)} className={`cursor-pointer rounded-lg border px-4 py-2 text-sm font-medium ${rehire === v ? 'border-brand-500 bg-brand-50 text-brand-800' : 'border-line hover:bg-canvas'}`}>
              <input type="radio" name="rehire" className="sr-only" checked={rehire === v} onChange={() => setRehire(v)} />
              {v ? 'Yes' : 'No'}
            </label>
          ))}
        </div>
        {errors.would_rehire && <p className="mt-1 text-sm text-red-700">{errors.would_rehire}</p>}
      </fieldset>
      <div className="flex justify-end gap-2">
        <Button type="button" variant="secondary" onClick={onCancel}>Cancel</Button>
        <Button type="submit" disabled={busy}>{busy ? 'Sending…' : 'Send feedback'}</Button>
      </div>
    </form>
  )
}
