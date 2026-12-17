import { Link } from 'react-router-dom'
import type { OpportunityCard } from '../api'
import { ButtonLink, MatchBadge, SkillChip, skillTone, TYPE_LABEL, formatDate } from './ui'

/** One listing in a result list: the key facts, the student's match score and which required skills they have. */
export function OpportunityRow({ opp }: { opp: OpportunityCard }) {
  return (
    <article className="flex flex-col gap-4 rounded-xl border border-line bg-white p-5 sm:flex-row sm:items-start">
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
          <span className="rounded bg-canvas px-2 py-0.5 font-semibold text-ink">{TYPE_LABEL[opp.type]}</span>
          <span>{opp.location}</span>
          <span aria-hidden>·</span>
          <span className={opp.deadline_passed ? 'font-semibold text-red-700' : ''}>
            {opp.deadline_passed ? 'Deadline passed' : `Apply by ${formatDate(opp.deadline)}`}
          </span>
        </div>
        <h3 className="mt-1.5 text-lg font-semibold leading-snug">
          <Link to={`/student/opportunities/${opp.id}`} className="hover:text-brand-700 hover:underline">
            {opp.title}
          </Link>
        </h3>
        <p className="text-sm text-muted">{opp.company_name}</p>
        <div className="mt-3 flex flex-wrap gap-1.5">
          {opp.skills.map((s) => (
            <SkillChip key={s.skill_id} name={s.name} weight={s.weight} tone={skillTone(s)} minLevel={s.min_level} yourLevel={s.your_level} />
          ))}
        </div>
      </div>
      <div className="flex items-center gap-3 sm:flex-col sm:items-end">
        <MatchBadge score={opp.match.score} />
        <ButtonLink to={`/student/opportunities/${opp.id}`} variant="secondary">
          View details
        </ButtonLink>
      </div>
    </article>
  )
}
