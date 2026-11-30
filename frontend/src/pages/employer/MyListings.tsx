import { useState } from 'react'
import { Link } from 'react-router-dom'
import { ApiError, api, type MyListing } from '../../api'
import { useToast } from '../../components/toast'
import { Button, ButtonLink, EmptyState, ErrorBox, ListingBadge, PageHeader, Spinner, TYPE_LABEL, formatDate, useLoad } from '../../components/ui'

export default function MyListings() {
  const toast = useToast()
  const { data, error, loading, reload } = useLoad(() => api.myListings())
  const [confirming, setConfirming] = useState<MyListing | null>(null)
  const [busy, setBusy] = useState(false)

  async function close(listing: MyListing) {
    setBusy(true)
    try {
      await api.closeListing(listing.id)
      toast('Listing closed. No new applications will be accepted.')
      setConfirming(null)
      reload()
    } catch (err) {
      toast(err instanceof ApiError ? err.message : 'Could not close the listing.', 'error')
      setConfirming(null)
      reload()
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <PageHeader title="My listings" subtitle="Listings become visible to students after an administrator approves them." action={<ButtonLink to="/employer/post">Post opportunity</ButtonLink>} />

      {loading ? (
        <Spinner />
      ) : error || !data ? (
        <ErrorBox error={error} onRetry={reload} />
      ) : data.length === 0 ? (
        <EmptyState title="You have not posted anything yet" text="Post an internship or project and choose the skills it needs." action={<ButtonLink to="/employer/post">Post opportunity</ButtonLink>} />
      ) : (
        <div className="overflow-x-auto rounded-xl border border-line bg-white">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-line bg-canvas text-xs uppercase tracking-wide text-muted">
              <tr>
                <th className="px-4 py-3">Title</th>
                <th className="px-4 py-3">Deadline</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Applicants</th>
                <th className="px-4 py-3" />
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {data.map((l) => (
                <tr key={l.id} className="align-top">
                  <td className="px-4 py-3">
                    <Link to={`/employer/listings/${l.id}`} className="font-medium hover:text-brand-700 hover:underline">{l.title}</Link>
                    <p className="text-xs text-muted">{TYPE_LABEL[l.type]}</p>
                  </td>
                  <td className="px-4 py-3 text-muted">{formatDate(l.deadline)}</td>
                  <td className="px-4 py-3">
                    <ListingBadge status={l.status} />
                    {l.status === 'removed' && l.removal_reason && (
                      <p className="mt-1.5 max-w-xs text-xs text-red-800">Reason: {l.removal_reason}</p>
                    )}
                  </td>
                  <td className="px-4 py-3 text-right tabular-nums">{l.applicant_count}</td>
                  <td className="px-4 py-3">
                    <div className="flex justify-end gap-3 text-sm font-semibold">
                      <Link to={`/employer/listings/${l.id}`} className="text-brand-700 hover:underline">
                        View
                      </Link>
                      <Link to={`/employer/applicants?listing=${l.id}`} className="text-brand-700 hover:underline">
                        Applicants
                      </Link>
                      {l.status === 'pending_approval' && (
                        <Link to={`/employer/listings/${l.id}/edit`} className="text-brand-700 hover:underline">
                          Edit
                        </Link>
                      )}
                      {l.status === 'approved' && (
                        <button onClick={() => setConfirming(l)} className="text-red-700 hover:underline">
                          Close
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {confirming && (
        <div className="fixed inset-0 z-50 grid place-items-center bg-black/40 px-4" role="dialog" aria-modal="true" aria-labelledby="close-title">
          <div className="w-full max-w-md rounded-xl bg-white p-6 shadow-xl">
            <h2 id="close-title" className="text-lg font-bold">Close “{confirming.title}”?</h2>
            <p className="mt-2 text-sm text-muted">Students will no longer find it and no new applications will be accepted. Applications you already received stay visible.</p>
            <div className="mt-5 flex justify-end gap-2">
              <Button variant="secondary" onClick={() => setConfirming(null)}>Cancel</Button>
              <Button variant="danger" disabled={busy} onClick={() => close(confirming)}>{busy ? 'Closing…' : 'Close listing'}</Button>
            </div>
          </div>
        </div>
      )}
    </>
  )
}
