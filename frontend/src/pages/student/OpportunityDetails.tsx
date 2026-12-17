import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ApiError, api } from '../../api'
import { useToast } from '../../components/toast'
import { Stars } from '../../components/Stars'
import { Button, ButtonLink, Card, EmptyState, ErrorBox, MatchBadge, SkillChip, skillTone, Spinner, TYPE_LABEL, formatDate, useLoad } from '../../components/ui'

export default function OpportunityDetails() {
  const { id } = useParams()
  const navigate = useNavigate()
  const toast = useToast()
  const [applying, setApplying] = useState(false)
  const { data, error, loading, reload } = useLoad(() => api.opportunity(Number(id)), [id])

  if (loading) return <Spinner label="Loading the opportunity" />
  if (error instanceof ApiError && error.status === 404) {
    return (
      <EmptyState
        title="This opportunity is not available"
        text="It may have been closed or removed."
        action={<ButtonLink to="/student/opportunities" variant="secondary">Back to opportunities</ButtonLink>}
      />
    )
  }
  if (error || !data) return <ErrorBox error={error} onRetry={reload} />

  async function apply() {
    setApplying(true)
    try {
      await api.apply(data!.id)
      toast('Application submitted. It is now Pending.')
      navigate('/student/applications')
    } catch (err) {
      toast(err instanceof ApiError ? err.message : 'Could not submit the application.', 'error')
      reload() // the page then shows the real current state (already applied, closed, ...)
    } finally {
      setApplying(false)
    }
  }

  const { match } = data
  return (
    <>
      <Link to="/student/opportunities" className="text-sm font-medium text-brand-700 hover:underline">
        ← Back to results
      </Link>

      <div className="mt-4 grid gap-4 lg:grid-cols-[1fr_340px]">
        <Card>
          <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
            <span className="rounded bg-canvas px-2 py-0.5 font-semibold text-ink">{TYPE_LABEL[data.type]}</span>
            <span>{data.location}</span>
            <span aria-hidden>·</span>
            <span>{data.duration}</span>
            <span aria-hidden>·</span>
            <span>{data.positions} {data.positions === 1 ? 'position' : 'positions'}</span>
          </div>
          <h1 className="mt-2 text-2xl font-bold tracking-tight">{data.title}</h1>
          <p className="text-muted">{data.company_name}</p>
          <Link to={`/student/companies/${data.employer_id}/reviews`} className="mt-1 inline-flex items-center gap-1.5 text-sm hover:underline">
            {data.company_review_count ? (
              <>
                <Stars value={data.company_rating ?? 0} />
                <span className="font-semibold">{data.company_rating?.toFixed(1)}</span>
                <span className="text-muted">({data.company_review_count} {data.company_review_count === 1 ? 'review' : 'reviews'} from students)</span>
              </>
            ) : (
              <span className="text-muted">No workplace reviews yet</span>
            )}
          </Link>
          <p className={`mt-3 text-sm ${data.deadline_passed ? 'font-semibold text-red-700' : 'text-muted'}`}>
            {data.deadline_passed ? 'Deadline passed on ' : 'Apply by '}
            {formatDate(data.deadline)}
          </p>
          <h2 className="mt-6 text-sm font-semibold uppercase tracking-wide text-muted">About this opportunity</h2>
          <p className="mt-2 whitespace-pre-line leading-relaxed">{data.description}</p>
        </Card>

        <div className="space-y-4">
          <Card>
            <div className="flex items-start gap-4">
              <MatchBadge score={match.score} size="lg" />
              <p className="text-sm">{match.explanation}</p>
            </div>
            <p className="mt-1 text-xs text-muted">
              Score = importance of the skills you have ({match.matched_weight}) ÷ importance of all required skills ({match.total_weight}).
            </p>

            <h2 className="mt-5 text-sm font-semibold">Required skills <span className="font-normal text-muted">(number = importance, 1–5)</span></h2>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {data.skills.map((s) => (
                <SkillChip key={s.skill_id} name={s.name} weight={s.weight} tone={skillTone(s)} minLevel={s.min_level} yourLevel={s.your_level} />
              ))}
            </div>
            {match.missing.length > 0 && (
              <p className="mt-3 text-sm text-muted">
                Already have some of the missing skills?{' '}
                <Link to="/student/profile" className="font-semibold text-brand-700 hover:underline">
                  Add them to your profile
                </Link>
              </p>
            )}
          </Card>

          <Card>
            <Button className="w-full" disabled={!data.can_apply || applying} onClick={apply}>
              {applying ? 'Submitting…' : data.has_applied ? 'Already applied' : 'Apply now'}
            </Button>
            {data.cannot_apply_reason && <p className="mt-2 text-center text-sm text-muted">{data.cannot_apply_reason}</p>}
            {data.has_applied && (
              <p className="mt-2 text-center text-sm">
                <Link to="/student/applications" className="font-semibold text-brand-700 hover:underline">
                  View my applications
                </Link>
              </p>
            )}
          </Card>
        </div>
      </div>
    </>
  )
}
