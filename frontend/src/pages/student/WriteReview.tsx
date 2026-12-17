import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ApiError, api } from '../../api'
import { StarInput } from '../../components/Stars'
import { useToast } from '../../components/toast'
import { Button, Card, EmptyState, ErrorBox, Field, PageHeader, Spinner, Textarea, TYPE_LABEL, formatDate, useLoad } from '../../components/ui'

const MIN = 20
const MAX = 1000

/** UC-29: a student reviews the workplace of an accepted internship or project. */
export default function WriteReview() {
  const id = Number(useParams().id)
  const navigate = useNavigate()
  const toast = useToast()
  const { data: apps, error, loading, reload } = useLoad(() => api.myApplications(), [])
  const [rating, setRating] = useState(0)
  const [recommend, setRecommend] = useState<boolean | null>(null)
  const [comment, setComment] = useState('')
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [saving, setSaving] = useState(false)

  if (loading) return <Spinner label="Loading placement" />
  if (error || !apps) return <ErrorBox error={error} onRetry={reload} />
  const app = apps.find((a) => a.id === id)

  const back = <Link to="/student/applications" className="text-sm font-medium text-brand-700 hover:underline">← My applications</Link>
  if (!app) return <>{back}<div className="mt-4"><EmptyState title="Placement not found" /></div></>
  if (app.review_state !== 'open') {
    const text =
      app.review_state === 'done'
        ? 'You have already reviewed this placement. Thank you.'
        : app.review_state === 'waiting'
          ? `You can review this ${app.type === 'project' ? 'project once it is finished' : 'internship after your first 30 days'}, from ${formatDate(app.review_opens_on!)}.`
          : 'Only an accepted internship or project can be reviewed.'
    return <>{back}<div className="mt-4"><EmptyState title="Review not available" text={text} /></div></>
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    const found: Record<string, string> = {}
    if (!rating) found.rating = 'Choose a rating from 1 to 5 stars'
    if (recommend === null) found.would_recommend = 'Choose yes or no'
    if (comment.trim().length < MIN) found.comment = `Write at least ${MIN} characters`
    setErrors(found)
    if (Object.keys(found).length) return
    setSaving(true)
    try {
      await api.writeReview({ application_id: id, rating, would_recommend: recommend!, comment: comment.trim() })
      toast('Thank you. Your review is published anonymously.')
      navigate('/student/applications')
    } catch (err) {
      if (err instanceof ApiError && Object.keys(err.fieldErrors).length) setErrors(err.fieldErrors)
      else toast(err instanceof ApiError ? err.message : 'Could not save the review.', 'error')
    } finally {
      setSaving(false)
    }
  }

  return (
    <>
      {back}
      <div className="mt-4 max-w-2xl">
        <PageHeader
          title={`Review ${app.company_name}`}
          subtitle={`${TYPE_LABEL[app.type]}: ${app.title}. Your review is anonymous: other users only see "Verified ${app.type === 'project' ? 'project member' : 'intern'}".`}
        />
        <Card>
          <form onSubmit={submit} noValidate className="space-y-5">
            <StarInput value={rating} onChange={setRating} error={errors.rating} />

            <fieldset>
              <legend className="text-sm font-medium">Would you recommend this workplace to other students?</legend>
              <div className="mt-2 flex gap-2">
                {[true, false].map((v) => (
                  <button
                    key={String(v)}
                    type="button"
                    aria-pressed={recommend === v}
                    onClick={() => setRecommend(v)}
                    className={`rounded-lg px-4 py-2 text-sm font-semibold ring-1 ${recommend === v ? 'bg-brand-600 text-white ring-brand-600' : 'bg-white text-ink ring-line hover:bg-canvas'}`}
                  >
                    {v ? 'Yes' : 'No'}
                  </button>
                ))}
              </div>
              {errors.would_recommend && <p className="mt-1 text-sm text-red-700">{errors.would_recommend}</p>}
            </fieldset>

            <Field label="Your experience" error={errors.comment} hint={`What was the work, the team and the support like? ${MIN} to ${MAX} characters.`}>
              <Textarea rows={6} maxLength={MAX} value={comment} onChange={(e) => setComment(e.target.value)} />
            </Field>
            <p className="-mt-3 text-right text-xs text-muted">{comment.trim().length}/{MAX}</p>

            <div className="flex gap-2">
              <Button type="submit" disabled={saving}>{saving ? 'Publishing…' : 'Publish review'}</Button>
              <Button type="button" variant="secondary" onClick={() => navigate('/student/applications')}>Cancel</Button>
            </div>
          </form>
        </Card>
      </div>
    </>
  )
}
