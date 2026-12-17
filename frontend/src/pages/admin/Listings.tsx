import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { ApiError, api, type FullListing } from '../../api'
import { useToast } from '../../components/toast'
import { Button, Card, EmptyState, ErrorBox, Field, ListingBadge, PageHeader, SkillChip, Spinner, TYPE_LABEL, Textarea, formatDate, useLoad } from '../../components/ui'

const TABS = [
  { key: 'pending_approval', label: 'Pending approval' },
  { key: 'approved', label: 'Approved' },
  { key: 'removed', label: 'Removed' },
] as const

export default function AdminListings() {
  const toast = useToast()
  const [params] = useSearchParams()
  const [tab, setTab] = useState<(typeof TABS)[number]['key']>(
    TABS.find((t) => t.key === params.get('tab'))?.key ?? 'pending_approval',
  )
  const { data, error, loading, reload } = useLoad(() => api.adminListings(tab), [tab])
  const [previewId, setPreviewId] = useState<number | null>(null)
  const [removing, setRemoving] = useState<FullListing | null>(null)
  const [reason, setReason] = useState('')
  const [reasonError, setReasonError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function approve(l: FullListing) {
    setBusy(true)
    try {
      await api.adminDecide(l.id, 'approve')
      toast(`“${l.title}” approved. Students can now see it.`)
    } catch (err) {
      toast(err instanceof ApiError ? err.message : 'Could not approve the listing.', 'error')
    } finally {
      setBusy(false)
      setPreviewId(null)
      reload()
    }
  }

  async function remove() {
    if (!removing) return
    if (!reason.trim()) {
      setReasonError('A reason is required. It is shown to the employer.')
      return
    }
    if (reason.trim().length > 500) {
      setReasonError('The reason can be at most 500 characters.')
      return
    }
    setBusy(true)
    try {
      await api.adminDecide(removing.id, 'remove', reason.trim())
      toast(`“${removing.title}” removed.`)
      setRemoving(null)
      setReason('')
      setPreviewId(null)
    } catch (err) {
      if (err instanceof ApiError && err.status === 400) setReasonError(err.message)
      else {
        toast(err instanceof ApiError ? err.message : 'Could not remove the listing.', 'error')
        setRemoving(null)
      }
    } finally {
      setBusy(false)
      reload()
    }
  }

  return (
    <>
      <PageHeader title="Listing moderation" subtitle="Review listings before students see them, and remove ones that should not be on the platform." />

      <div role="tablist" aria-label="Listing status" className="mb-4 flex gap-1.5">
        {TABS.map((t) => (
          <button
            key={t.key}
            role="tab"
            aria-selected={tab === t.key}
            onClick={() => { setTab(t.key); setPreviewId(null) }}
            className={`rounded-full px-3.5 py-1.5 text-sm font-semibold ${tab === t.key ? 'bg-brand-600 text-white' : 'bg-white text-muted ring-1 ring-line hover:text-ink'}`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {loading ? (
        <Spinner />
      ) : error || !data ? (
        <ErrorBox error={error} onRetry={reload} />
      ) : data.length === 0 ? (
        <EmptyState title={tab === 'pending_approval' ? 'Nothing waiting for review' : 'No listings here'} text={tab === 'pending_approval' ? 'New listings from employers will appear here.' : undefined} />
      ) : (
        <div className="space-y-3">
          {data.map((l) => (
            <Card key={l.id}>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
                    <ListingBadge status={l.status} />
                    <span>{TYPE_LABEL[l.type]}</span>
                    <span aria-hidden>·</span>
                    <span>
                      {l.reviewed_at && l.status !== 'pending_approval'
                        ? `${l.status === 'approved' ? 'Approved' : 'Removed'} ${formatDate(l.reviewed_at)}`
                        : `Submitted ${formatDate(l.created_at)}`}
                    </span>
                  </div>
                  <h2 className="mt-1 text-lg font-semibold">{l.title}</h2>
                  <p className="text-sm text-muted">{l.company_name} · {l.location}</p>
                  {l.status === 'removed' && l.removal_reason && <p className="mt-1 text-sm text-red-800">Reason: {l.removal_reason}</p>}
                </div>
                <div className="flex gap-2">
                  <Button variant="secondary" onClick={() => setPreviewId(previewId === l.id ? null : l.id)} aria-expanded={previewId === l.id}>
                    {previewId === l.id ? 'Hide preview' : 'Preview'}
                  </Button>
                  {l.status === 'pending_approval' && (
                    <Button disabled={busy} onClick={() => approve(l)}>Approve</Button>
                  )}
                  {(l.status === 'pending_approval' || l.status === 'approved') && (
                    <Button variant="danger" onClick={() => { setRemoving(l); setReason(''); setReasonError(null) }}>Remove</Button>
                  )}
                </div>
              </div>
              {previewId === l.id && (
                <div className="mt-4 border-t border-line pt-4 text-sm">
                  <p className="text-muted">{l.duration} · {l.positions} {l.positions === 1 ? 'position' : 'positions'} · deadline {formatDate(l.deadline)}</p>
                  <p className="mt-3 whitespace-pre-line">{l.description}</p>
                  <p className="mt-4 text-xs font-semibold uppercase tracking-wide text-muted">Required skills (importance)</p>
                  <div className="mt-1 flex flex-wrap gap-1.5">
                    {l.skills.map((s) => <SkillChip key={s.skill_id} name={s.name} weight={s.weight} />)}
                  </div>
                </div>
              )}
            </Card>
          ))}
        </div>
      )}

      {removing && (
        <div className="fixed inset-0 z-50 grid place-items-center bg-black/40 px-4" role="dialog" aria-modal="true" aria-labelledby="remove-title">
          <div className="w-full max-w-md rounded-xl bg-white p-6 shadow-xl">
            <h2 id="remove-title" className="text-lg font-bold">Remove “{removing.title}”?</h2>
            <p className="mt-1 text-sm text-muted">The listing is taken off the platform. The employer will see your reason.</p>
            <div className="mt-4">
              <Field label="Reason" error={reasonError ?? undefined} hint="1 to 500 characters">
                <Textarea rows={3} value={reason} onChange={(e) => setReason(e.target.value)} autoFocus />
              </Field>
            </div>
            <div className="mt-5 flex justify-end gap-2">
              <Button variant="secondary" onClick={() => setRemoving(null)}>Cancel</Button>
              <Button variant="danger" disabled={busy} onClick={remove}>{busy ? 'Removing…' : 'Remove listing'}</Button>
            </div>
          </div>
        </div>
      )}
    </>
  )
}
