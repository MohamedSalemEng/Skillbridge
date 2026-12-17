import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { ApiError, api, type AdminUser } from '../../api'
import { useToast } from '../../components/toast'
import { Button, EmptyState, ErrorBox, Input, Modal, PageHeader, Select, Spinner, formatDate, useLoad } from '../../components/ui'

const ROLE_LABEL = { student: 'Student', employer: 'Employer', admin: 'Administrator' } as const
type Action = { kind: 'suspend' | 'reactivate' | 'delete'; user: AdminUser }

/** UC-27, FR-19: find accounts and suspend, reactivate or delete them, always after a confirmation. */
export default function AdminUsers() {
  const toast = useToast()
  const [params, setParams] = useSearchParams()
  const role = params.get('role') ?? ''
  const status = params.get('status') ?? ''
  const page = Number(params.get('page')) || 1
  const [q, setQ] = useState(params.get('q') ?? '')
  const [action, setAction] = useState<Action | null>(null)
  const [busy, setBusy] = useState(false)
  const query = params.get('q') ?? ''
  const { data, error, loading, reload } = useLoad(
    () => api.adminUsers({ q: query || undefined, role: role || undefined, status: status || undefined, page }),
    [query, role, status, page],
  )

  function set(changes: Record<string, string>) {
    const next = new URLSearchParams(params)
    for (const [k, v] of Object.entries(changes)) (v ? next.set(k, v) : next.delete(k))
    if (!('page' in changes)) next.delete('page')
    setParams(next, { replace: true })
  }
  // Search as the administrator types, after a short pause.
  useEffect(() => {
    if (q === query) return
    const t = setTimeout(() => set({ q: q.trim() }), 300)
    return () => clearTimeout(t)
  }, [q]) // eslint-disable-line react-hooks/exhaustive-deps

  async function confirm() {
    if (!action) return
    setBusy(true)
    const { kind, user } = action
    try {
      if (kind === 'suspend') await api.suspendUser(user.id)
      else if (kind === 'reactivate') await api.reactivateUser(user.id)
      else await api.deleteUser(user.id)
      toast({ suspend: `${user.full_name} suspended`, reactivate: `${user.full_name} reactivated`, delete: `${user.full_name} deleted` }[kind])
    } catch (err) {
      toast(err instanceof ApiError ? err.message : 'Something went wrong.', 'error')
    } finally {
      setBusy(false)
      setAction(null)
      reload()  // also covers flow 6a: a user who no longer exists disappears from the list
    }
  }

  return (
    <>
      <PageHeader title="Users" subtitle="Suspended users cannot log in, and any open session ends at once." />
      <div className="mb-4 grid gap-3 sm:grid-cols-[1fr_11rem_11rem]">
        <Input type="search" aria-label="Search users" placeholder="Search by name, email or company" value={q} onChange={(e) => setQ(e.target.value)} />
        <Select aria-label="Role" value={role} onChange={(e) => set({ role: e.target.value })}>
          <option value="">All roles</option>
          <option value="student">Students</option>
          <option value="employer">Employers</option>
          <option value="admin">Administrators</option>
        </Select>
        <Select aria-label="Status" value={status} onChange={(e) => set({ status: e.target.value })}>
          <option value="">Any status</option>
          <option value="active">Active</option>
          <option value="suspended">Suspended</option>
          <option value="unverified">Email not confirmed</option>
        </Select>
      </div>

      {loading && !data ? <Spinner label="Loading users" /> : error || !data ? <ErrorBox error={error} onRetry={reload} /> : data.total === 0 ? (
        <EmptyState title="No users found" text="Try another search or clear the filters." />
      ) : (
        <>
          <p className="mb-2 text-sm text-muted" aria-live="polite">{data.total} {data.total === 1 ? 'user' : 'users'}</p>
          <div className="overflow-x-auto rounded-xl border border-line bg-white">
            <table className="w-full min-w-[760px] text-left text-sm">
              <thead className="border-b border-line bg-canvas text-xs uppercase tracking-wide text-muted">
                <tr>
                  <th className="px-4 py-3">User</th>
                  <th className="px-4 py-3">Role</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Joined</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {data.items.map((u) => (
                  <tr key={u.id} className={u.is_active ? '' : 'bg-red-50/40'}>
                    <td className="px-4 py-3">
                      <p className="font-medium">{u.full_name}</p>
                      <p className="text-xs text-muted">{u.email}{u.company_name && ` · ${u.company_name}`}</p>
                    </td>
                    <td className="px-4 py-3">{ROLE_LABEL[u.role]}</td>
                    <td className="px-4 py-3">
                      <span className={`inline-flex rounded-full px-2 py-0.5 text-xs font-semibold ring-1 ${u.is_active ? 'bg-emerald-50 text-emerald-700 ring-emerald-200' : 'bg-red-50 text-red-700 ring-red-200'}`}>
                        {u.is_active ? 'Active' : 'Suspended'}
                      </span>
                      {!u.email_verified && <span className="ml-1.5 text-xs text-muted">email not confirmed</span>}
                    </td>
                    <td className="px-4 py-3 text-muted">{formatDate(u.created_at)}</td>
                    <td className="px-4 py-3 text-right">
                      {u.role === 'admin' ? <span className="text-xs text-muted">Protected</span> : (
                        <div className="flex justify-end gap-2">
                          {u.is_active
                            ? <Button variant="secondary" className="!px-3 !py-1 text-xs" onClick={() => setAction({ kind: 'suspend', user: u })}>Suspend</Button>
                            : <Button variant="secondary" className="!px-3 !py-1 text-xs" onClick={() => setAction({ kind: 'reactivate', user: u })}>Reactivate</Button>}
                          <Button variant="ghost" className="!px-3 !py-1 text-xs text-red-700 hover:bg-red-50" onClick={() => setAction({ kind: 'delete', user: u })}>Delete</Button>
                        </div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {data.pages > 1 && (
            <div className="mt-3 flex items-center justify-end gap-2 text-sm">
              <Button variant="secondary" disabled={page <= 1} onClick={() => set({ page: String(page - 1) })}>Previous</Button>
              <span className="text-muted">Page {data.page} of {data.pages}</span>
              <Button variant="secondary" disabled={page >= data.pages} onClick={() => set({ page: String(page + 1) })}>Next</Button>
            </div>
          )}
        </>
      )}

      {action && (
        <Modal title={{ suspend: 'Suspend this account?', reactivate: 'Reactivate this account?', delete: 'Delete this account?' }[action.kind]} onClose={() => setAction(null)}>
          <p className="text-sm">
            <strong>{action.user.full_name}</strong> ({action.user.email})
          </p>
          <p className="mt-2 text-sm text-muted">
            {action.kind === 'suspend' && 'They will not be able to log in, and their open session ends now. Their data is kept and you can reactivate them later.'}
            {action.kind === 'reactivate' && 'They will be able to log in again.'}
            {action.kind === 'delete' && (action.user.role === 'employer'
              ? 'This permanently removes the account, the company profile, all its listings and the applications to them. It cannot be undone.'
              : 'This permanently removes the account, the profile, skills, CV and all applications. It cannot be undone.')}
          </p>
          <div className="mt-5 flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setAction(null)}>Cancel</Button>
            <Button variant={action.kind === 'delete' ? 'danger' : 'primary'} disabled={busy} onClick={confirm}>
              {busy ? 'Working…' : { suspend: 'Suspend', reactivate: 'Reactivate', delete: 'Delete permanently' }[action.kind]}
            </Button>
          </div>
        </Modal>
      )}
    </>
  )
}
