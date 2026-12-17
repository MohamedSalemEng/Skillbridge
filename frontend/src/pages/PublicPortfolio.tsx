import { Link, useParams } from 'react-router-dom'
import { api } from '../api'
import CvDocument from '../components/CvDocument'
import { EmptyState, Spinner, useLoad } from '../components/ui'

/** UC-36: a student's public portfolio, opened from a shared link without logging in. */
export default function PublicPortfolio() {
  const slug = useParams().slug ?? ''
  const { data, loading, error } = useLoad(() => api.publicPortfolio(slug), [slug])
  return (
    <div className="min-h-screen bg-canvas px-4 py-8">
      <div className="mx-auto mb-4 flex max-w-[800px] items-center justify-between print:hidden">
        <Link to="/" className="flex items-center gap-2 font-bold"><span className="grid size-7 place-items-center rounded-lg bg-brand-600 text-sm text-white">S</span>SkillBridge</Link>
        {data && <span className="text-xs text-muted">Portfolio shared by the student</span>}
      </div>
      {loading ? <Spinner label="Loading portfolio" /> : error || !data ? (
        <div className="mx-auto max-w-md"><EmptyState title="Portfolio not available" text="The link is wrong, or the student has turned their public portfolio off." /></div>
      ) : (
        <CvDocument cv={data} publicView />
      )}
    </div>
  )
}
