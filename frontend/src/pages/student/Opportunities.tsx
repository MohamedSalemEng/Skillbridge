import { useEffect, useState, type FormEvent } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api } from '../../api'
import { OpportunityRow } from '../../components/OpportunityRow'
import { Button, EmptyState, ErrorBox, Input, PageHeader, Select, Spinner, useLoad } from '../../components/ui'

export default function Opportunities() {
  const [params, setParams] = useSearchParams()
  const q = params.get('q') ?? ''
  const type = params.get('type') ?? ''
  const location = params.get('location') ?? ''
  const skillId = params.get('skill_id') ?? ''
  const sort = params.get('sort') ?? 'best_match'
  const page = Number(params.get('page') ?? '1') || 1

  // Typed values are applied when the form is submitted; the URL holds the applied filters.
  const [draft, setDraft] = useState({ q, type, location, skillId })
  useEffect(() => setDraft({ q, type, location, skillId }), [q, type, location, skillId])

  const skills = useLoad(() => api.skills(''), [])
  const results = useLoad(
    () => api.browse({ q, type, location, skill_id: skillId, sort, page }),
    [q, type, location, skillId, sort, page],
  )

  function update(next: Record<string, string>) {
    const merged = new URLSearchParams(params)
    for (const [k, v] of Object.entries(next)) v ? merged.set(k, v) : merged.delete(k)
    setParams(merged)
  }
  function applyFilters(e: FormEvent) {
    e.preventDefault()
    update({ q: draft.q.trim(), type: draft.type, location: draft.location.trim(), skill_id: draft.skillId, page: '' })
  }
  function clearFilters() {
    setParams(new URLSearchParams())
  }
  const filtered = Boolean(q || type || location || skillId)

  return (
    <>
      <PageHeader title="Opportunities" subtitle="Approved internships and projects, ranked by how well you match." />

      <form onSubmit={applyFilters} className="rounded-xl border border-line bg-white p-4" role="search">
        <div className="grid gap-3 md:grid-cols-[2fr_1fr_1fr_1fr]">
          <Input
            aria-label="Search"
            placeholder="Search title, company or skill"
            value={draft.q}
            onChange={(e) => setDraft({ ...draft, q: e.target.value })}
          />
          <Select aria-label="Type" value={draft.type} onChange={(e) => setDraft({ ...draft, type: e.target.value })}>
            <option value="">Any type</option>
            <option value="internship">Internship</option>
            <option value="project">Project</option>
          </Select>
          <Input
            aria-label="Location"
            placeholder="Location"
            value={draft.location}
            onChange={(e) => setDraft({ ...draft, location: e.target.value })}
          />
          <Select aria-label="Required skill" value={draft.skillId} onChange={(e) => setDraft({ ...draft, skillId: e.target.value })}>
            <option value="">Any skill</option>
            {skills.data?.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </Select>
        </div>
        <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex gap-2">
            <Button type="submit">Apply filters</Button>
            {filtered && (
              <Button type="button" variant="ghost" onClick={clearFilters}>
                Clear
              </Button>
            )}
          </div>
          <label className="flex items-center gap-2 text-sm">
            <span className="text-muted">Sort by</span>
            <Select aria-label="Sort by" value={sort} onChange={(e) => update({ sort: e.target.value === 'best_match' ? '' : e.target.value, page: '' })} className="w-auto">
              <option value="best_match">Best match</option>
              <option value="newest">Newest</option>
              <option value="deadline">Closest deadline</option>
            </Select>
          </label>
        </div>
      </form>

      <div className="mt-5 space-y-3">
        {results.loading ? (
          <Spinner label="Searching" />
        ) : results.error || !results.data ? (
          <ErrorBox error={results.error} onRetry={results.reload} />
        ) : results.data.items.length === 0 ? (
          <EmptyState
            title="No opportunities match"
            text={filtered ? 'Try removing a filter or searching for something broader.' : 'No approved opportunities are open right now.'}
            action={filtered ? <Button variant="secondary" onClick={clearFilters}>Clear filters</Button> : undefined}
          />
        ) : (
          <>
            <p className="text-sm text-muted">
              {results.data.total} {results.data.total === 1 ? 'result' : 'results'}
            </p>
            {results.data.items.map((o) => (
              <OpportunityRow key={o.id} opp={o} />
            ))}
            {results.data.total_pages > 1 && (
              <nav aria-label="Pagination" className="flex items-center justify-center gap-3 pt-2">
                <Button variant="secondary" disabled={page <= 1} onClick={() => update({ page: String(page - 1) })}>
                  Previous
                </Button>
                <span className="text-sm text-muted">
                  Page {results.data.page} of {results.data.total_pages}
                </span>
                <Button variant="secondary" disabled={page >= results.data.total_pages} onClick={() => update({ page: String(page + 1) })}>
                  Next
                </Button>
              </nav>
            )}
          </>
        )}
      </div>
    </>
  )
}
