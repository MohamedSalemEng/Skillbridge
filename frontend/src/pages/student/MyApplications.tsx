import { Link, useSearchParams } from 'react-router-dom'
import { api, type ApplicationStatus } from '../../api'
import { APPLICATION_LABEL, ButtonLink, EmptyState, ErrorBox, PageHeader, Spinner, StatusBadge, formatDate, useLoad } from '../../components/ui'

const TABS: ('all' | ApplicationStatus)[] = ['all', 'pending', 'under_review', 'shortlisted', 'accepted', 'rejected']

export default function MyApplications() {
  const [params, setParams] = useSearchParams()
  const raw = params.get('status') ?? 'all'
  const tab = (TABS as string[]).includes(raw) ? raw : 'all'
  const { data, error, loading, reload } = useLoad(() => api.myApplications(tab === 'all' ? undefined : tab), [tab])

  return (
    <>
      <PageHeader title="My applications" subtitle="The status of every application is set by the employer." />

      <div role="tablist" aria-label="Filter by status" className="mb-4 flex flex-wrap gap-1.5">
        {TABS.map((t) => (
          <button
            key={t}
            role="tab"
            aria-selected={tab === t}
            onClick={() => setParams(t === 'all' ? {} : { status: t })}
            className={`rounded-full px-3.5 py-1.5 text-sm font-semibold ${tab === t ? 'bg-brand-600 text-white' : 'bg-white text-muted ring-1 ring-line hover:text-ink'}`}
          >
            {t === 'all' ? 'All' : APPLICATION_LABEL[t]}
          </button>
        ))}
      </div>

      {loading ? (
        <Spinner />
      ) : error || !data ? (
        <ErrorBox error={error} onRetry={reload} />
      ) : data.length === 0 ? (
        <EmptyState
          title={tab === 'all' ? 'You have not applied yet' : 'No applications with this status'}
          text={tab === 'all' ? 'Find an opportunity that matches your skills and apply.' : undefined}
          action={tab === 'all' ? <ButtonLink to="/student/opportunities">Browse opportunities</ButtonLink> : undefined}
        />
      ) : (
        <div className="overflow-x-auto rounded-xl border border-line bg-white">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-line bg-canvas text-xs uppercase tracking-wide text-muted">
              <tr>
                <th className="px-4 py-3">Opportunity</th>
                <th className="px-4 py-3">Company</th>
                <th className="px-4 py-3">Applied</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3" />
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {data.map((a) => (
                <tr key={a.id}>
                  <td className="px-4 py-3 font-medium">{a.title}</td>
                  <td className="px-4 py-3 text-muted">{a.company_name}</td>
                  <td className="px-4 py-3 text-muted">{formatDate(a.created_at)}</td>
                  <td className="px-4 py-3">
                    <StatusBadge status={a.status} />
                  </td>
                  <td className="px-4 py-3 text-right">
                    <Link to={`/student/opportunities/${a.opportunity_id}`} className="font-semibold text-brand-700 hover:underline">
                      View
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}
