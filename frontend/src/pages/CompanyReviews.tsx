import { Link, useParams } from 'react-router-dom'
import { api } from '../api'
import { Stars } from '../components/Stars'
import { Card, EmptyState, ErrorBox, PageHeader, Spinner, formatDate, useLoad } from '../components/ui'

/** A company's workplace reviews (FR-30). Students open it from a listing; employers see their own. */
export default function CompanyReviews({ own = false }: { own?: boolean }) {
  const employerId = Number(useParams().id)
  const { data, error, loading, reload } = useLoad(
    () => (own ? api.myCompanyReviews() : api.companyReviews(employerId)),
    [own, employerId],
  )
  if (loading) return <Spinner label="Loading reviews" />
  if (error || !data) return <ErrorBox error={error} onRetry={reload} />

  return (
    <>
      {!own && (
        <button onClick={() => history.back()} className="mb-3 text-sm font-medium text-brand-700 hover:underline">
          ← Back
        </button>
      )}
      <PageHeader
        title={own ? 'Reviews of your company' : `Reviews of ${data.company_name}`}
        subtitle="Written by students after an accepted internship or a finished project. Reviews are anonymous."
      />

      {data.count === 0 ? (
        <EmptyState
          title="No reviews yet"
          text={own ? 'Students can review your company 30 days after being accepted to an internship, or when a project ends.' : undefined}
        />
      ) : (
        <div className="grid gap-4 lg:grid-cols-[280px_1fr]">
          <Card className="h-fit">
            <p className="text-4xl font-bold tabular-nums">{data.average?.toFixed(1)}</p>
            <Stars value={data.average ?? 0} size="lg" />
            <p className="mt-1 text-sm text-muted">{data.count} {data.count === 1 ? 'review' : 'reviews'}</p>
            <p className="mt-4 text-sm"><span className="font-semibold">{data.recommend_percent}%</span> would recommend it to other students</p>
          </Card>
          <ul className="space-y-3">
            {data.reviews.map((r) => (
              <li key={r.id}>
                <Card>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <Stars value={r.rating} />
                    <span className="text-xs text-muted">{formatDate(r.created_at)}</span>
                  </div>
                  <p className="mt-2 whitespace-pre-line text-sm leading-relaxed">{r.comment}</p>
                  <p className="mt-3 text-xs text-muted">
                    {r.reviewer} · {r.opportunity_title} · {r.would_recommend ? 'Recommends' : 'Does not recommend'}
                  </p>
                </Card>
              </li>
            ))}
          </ul>
        </div>
      )}
      {own && (
        <p className="mt-6 text-xs text-muted">
          Want more reviews? Accept students in <Link to="/employer/applicants" className="text-brand-700 hover:underline">Applicants</Link>.
        </p>
      )}
    </>
  )
}
