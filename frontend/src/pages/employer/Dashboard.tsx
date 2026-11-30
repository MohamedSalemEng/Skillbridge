import { Link } from 'react-router-dom'
import { api, type ApplicationStatus } from '../../api'
import { APPLICATION_LABEL, ButtonLink, Card, EmptyState, ErrorBox, ListingBadge, PageHeader, Spinner, useLoad } from '../../components/ui'

const STATUSES: ApplicationStatus[] = ['pending', 'under_review', 'shortlisted', 'accepted', 'rejected']

export default function EmployerDashboard() {
  const { data, error, loading, reload } = useLoad(() => api.employerDashboard())
  if (loading) return <Spinner />
  if (error || !data) return <ErrorBox error={error} onRetry={reload} />

  return (
    <>
      <PageHeader title="Dashboard" subtitle="Your listings and applicants at a glance." action={<ButtonLink to="/employer/post">Post opportunity</ButtonLink>} />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <p className="text-sm text-muted">Active listings</p>
          <p className="mt-1 text-3xl font-bold tabular-nums">{data.active_listings}</p>
        </Card>
        <Card>
          <p className="text-sm text-muted">Total applicants</p>
          <p className="mt-1 text-3xl font-bold tabular-nums">{data.total_applicants}</p>
        </Card>
        <Card className="sm:col-span-2">
          <p className="text-sm text-muted">Applicants by status</p>
          <ul className="mt-2 grid grid-cols-5 gap-2 text-center">
            {STATUSES.map((s) => (
              <li key={s}>
                <p className="text-xl font-bold tabular-nums">{data.applicants_by_status[s]}</p>
                <p className="text-[11px] leading-tight text-muted">{APPLICATION_LABEL[s]}</p>
              </li>
            ))}
          </ul>
        </Card>
      </div>

      <h2 className="mb-3 mt-8 text-lg font-bold">Listings</h2>
      {data.listings.length === 0 ? (
        <EmptyState title="No listings yet" text="Post your first opportunity to start receiving applications." action={<ButtonLink to="/employer/post">Post opportunity</ButtonLink>} />
      ) : (
        <div className="overflow-x-auto rounded-xl border border-line bg-white">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-line bg-canvas text-xs uppercase tracking-wide text-muted">
              <tr>
                <th className="px-4 py-3">Title</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Applicants</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {data.listings.map((l) => (
                <tr key={l.id}>
                  <td className="px-4 py-3 font-medium">
                    <Link to={`/employer/applicants?listing=${l.id}`} className="hover:text-brand-700 hover:underline">
                      {l.title}
                    </Link>
                  </td>
                  <td className="px-4 py-3">
                    <ListingBadge status={l.status} />
                  </td>
                  <td className="px-4 py-3 text-right tabular-nums">{l.applicants}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}
