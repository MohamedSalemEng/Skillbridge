import { useEffect, useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import {
  ApiError, LEVEL_NAME, api,
  type Career, type CheckinMood, type GapStatus, type Goal, type GoalStatus, type LevelPoint, type Roadmap, type Skill, type TrackedSkill,
} from '../../api'
import { useToast } from '../../components/toast'
import { Button, Card, EmptyState, ErrorBox, Field, Input, PageHeader, Select, Spinner, Textarea, formatDate, useLoad } from '../../components/ui'

const TABS = [
  ['skills', 'Skills & progress'],
  ['goals', 'Goals'],
  ['roadmap', 'Career roadmap'],
  ['targets', 'For my target internships'],
] as const
type Tab = (typeof TABS)[number][0]

/** UC-31 to UC-33: track skill levels over time, set learning goals, follow a career roadmap. */
export default function MyGrowth() {
  const [params, setParams] = useSearchParams()
  const raw = params.get('tab')
  const tab: Tab = (TABS.map((t) => t[0]) as string[]).includes(raw ?? '') ? (raw as Tab) : 'skills'
  return (
    <>
      <PageHeader title="My growth" subtitle="Track your skill levels, set goals and follow a learning roadmap for the career you want." />
      <div role="tablist" aria-label="Growth sections" className="mb-5 flex flex-wrap gap-1.5">
        {TABS.map(([id, label]) => (
          <button
            key={id}
            role="tab"
            aria-selected={tab === id}
            onClick={() => setParams(id === 'skills' ? {} : { tab: id })}
            className={`rounded-full px-3.5 py-1.5 text-sm font-semibold ${tab === id ? 'bg-brand-600 text-white' : 'bg-white text-muted ring-1 ring-line hover:text-ink'}`}
          >
            {label}
          </button>
        ))}
      </div>
      {tab === 'skills' && <SkillsTab />}
      {tab === 'goals' && <GoalsTab />}
      {tab === 'roadmap' && <RoadmapTab />}
      {tab === 'targets' && <TargetsTab />}
    </>
  )
}

// ---------- shared bits ----------
export function LevelDots({ level, target }: { level: number | null; target?: number }) {
  const label = `${level ? LEVEL_NAME[level] : 'Not started'}${target ? ` of ${LEVEL_NAME[target]}` : ''}`
  return (
    <span role="img" aria-label={label} title={label} className="inline-flex gap-1">
      {[1, 2, 3, 4].map((n) => (
        <span
          key={n}
          className={`size-2.5 rounded-full ${level && n <= level ? 'bg-brand-600' : target && n <= target ? 'bg-brand-200' : 'bg-slate-200'}`}
        />
      ))}
    </span>
  )
}

const GAP_BADGE: Record<GapStatus, [string, string]> = {
  met: ['Reached', 'bg-emerald-50 text-emerald-700 ring-emerald-200'],
  below: ['Keep going', 'bg-amber-50 text-amber-800 ring-amber-200'],
  missing: ['To learn', 'bg-slate-100 text-slate-700 ring-slate-200'],
}
function GapBadge({ status }: { status: GapStatus }) {
  const [text, cls] = GAP_BADGE[status]
  return <span className={`shrink-0 rounded-full px-2 py-0.5 text-xs font-semibold ring-1 ${cls}`}>{text}</span>
}

const GOAL_BADGE: Record<GoalStatus, [string, string]> = {
  achieved: ['Achieved', 'bg-emerald-50 text-emerald-700 ring-emerald-200'],
  in_progress: ['In progress', 'bg-sky-50 text-sky-800 ring-sky-200'],
  overdue: ['Overdue', 'bg-red-50 text-red-700 ring-red-200'],
  not_started: ['Not started', 'bg-slate-100 text-slate-700 ring-slate-200'],
}
function GoalBadge({ status }: { status: GoalStatus }) {
  const [text, cls] = GOAL_BADGE[status]
  return <span className={`shrink-0 rounded-full px-2 py-0.5 text-xs font-semibold ring-1 ${cls}`}>{text}</span>
}

/** Step chart of a skill's level over time (FR-32). */
function LevelHistory({ points, name }: { points: LevelPoint[]; name: string }) {
  if (points.length < 2) return <p className="text-xs text-muted">Change the level as you improve to see your progress here.</p>
  const W = 220, H = 52, pad = 4
  const t = points.map((p) => new Date(p.changed_at).getTime())
  const now = Date.now()
  const t0 = t[0], span = Math.max(now - t0, 1)
  const x = (ms: number) => pad + ((ms - t0) / span) * (W - 2 * pad)
  const y = (lv: number) => H - pad - ((lv - 1) / 3) * (H - 2 * pad)
  let d = `M ${x(t[0])} ${y(points[0].level)}`
  for (let i = 1; i < points.length; i++) d += ` H ${x(t[i])} V ${y(points[i].level)}`
  d += ` H ${x(now)}`
  const first = points[0], last = points[points.length - 1]
  return (
    <figure>
      <svg width="100%" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${name}: from ${LEVEL_NAME[first.level]} on ${formatDate(first.changed_at)} to ${LEVEL_NAME[last.level]} on ${formatDate(last.changed_at)}`} className="h-14 w-full max-w-[260px]">
        {[1, 2, 3, 4].map((lv) => <line key={lv} x1={pad} x2={W - pad} y1={y(lv)} y2={y(lv)} stroke="#eef0f3" />)}
        <path d={d} fill="none" stroke="var(--color-brand-600)" strokeWidth="2" strokeLinejoin="round" />
        {points.map((p, i) => <circle key={i} cx={x(t[i])} cy={y(p.level)} r="2.5" fill="var(--color-brand-600)" />)}
      </svg>
      <figcaption className="text-[11px] text-muted">Since {formatDate(first.changed_at)} · {points.length - 1} {points.length === 2 ? 'change' : 'changes'}</figcaption>
    </figure>
  )
}

// ---------- tab: skills (FR-32) ----------
function SkillsTab() {
  const toast = useToast()
  const { data, error, loading, reload, setData } = useLoad(() => api.trackedSkills(), [])
  if (loading) return <Spinner label="Loading your skills" />
  if (error || !data) return <ErrorBox error={error} onRetry={reload} />
  if (data.length === 0)
    return <EmptyState title="No skills yet" text="Add your skills and their levels in your profile to start tracking." action={<Link to="/student/profile" className="font-semibold text-brand-700 hover:underline">Go to profile</Link>} />

  async function change(s: TrackedSkill, level: number) {
    try {
      setData(await api.setLevel(s.skill_id, level))
      toast(`${s.name} is now ${LEVEL_NAME[level]}.`)
    } catch (err) {
      toast(err instanceof ApiError ? err.message : 'Could not change the level.', 'error')
    }
  }

  const counts = [4, 3, 2, 1].map((lv) => [lv, data.filter((s) => s.level === lv).length] as const)
  return (
    <>
      <p className="mb-4 flex flex-wrap gap-x-4 gap-y-1 text-sm text-muted">
        {counts.map(([lv, n]) => <span key={lv}><span className="font-semibold text-ink">{n}</span> {LEVEL_NAME[lv]}</span>)}
        <Link to="/student/profile" className="ml-auto font-semibold text-brand-700 hover:underline">+ Add a skill</Link>
      </p>
      <ul className="grid gap-3 md:grid-cols-2">
        {data.map((s) => (
          <li key={s.skill_id}>
            <Card className="h-full">
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0 flex-1">
                  <h3 className="font-semibold break-words">{s.name}</h3>
                  <div className="mt-1"><LevelDots level={s.level} target={s.goal?.status !== 'achieved' ? s.goal?.target_level : undefined} /></div>
                </div>
                <div className="w-36 shrink-0">
                  <Select aria-label={`Level in ${s.name}`} value={s.level} onChange={(e) => change(s, Number(e.target.value))} className="py-1.5 text-sm">
                    {[1, 2, 3, 4].map((l) => <option key={l} value={l}>{LEVEL_NAME[l]}</option>)}
                  </Select>
                </div>
              </div>
              <div className="mt-3"><LevelHistory points={s.history} name={s.name} /></div>
              {s.goal && (
                <p className="mt-2 flex flex-wrap items-center gap-2 text-xs text-muted">
                  <GoalBadge status={s.goal.status} />
                  Goal: {LEVEL_NAME[s.goal.target_level]}{s.goal.target_date ? ` by ${formatDate(s.goal.target_date)}` : ''}
                </p>
              )}
            </Card>
          </li>
        ))}
      </ul>
    </>
  )
}

// ---------- tab: goals (FR-33) ----------
function GoalsTab() {
  const toast = useToast()
  const { data, error, loading, reload, setData } = useLoad(() => api.goals(), [])
  const [text, setText] = useState('')
  const [found, setFound] = useState<Skill[]>([])
  const [skill, setSkill] = useState<Skill | null>(null)
  const [target, setTarget] = useState(3)
  const [date, setDate] = useState('')
  const [errors, setErrors] = useState<Record<string, string>>({})

  useEffect(() => {
    if (!text.trim() || skill?.name === text) return setFound([])
    const h = setTimeout(() => api.skills(text.trim()).then(setFound, () => {}), 250)
    return () => clearTimeout(h)
  }, [text, skill])

  if (loading) return <Spinner label="Loading goals" />
  if (error || !data) return <ErrorBox error={error} onRetry={reload} />

  async function save(e: FormEvent) {
    e.preventDefault()
    if (!skill) return setErrors({ skill: 'Choose a skill from the list' })
    setErrors({})
    try {
      setData(await api.setGoal({ skill_id: skill.id, target_level: target, target_date: date || null }))
      toast(`Goal set: ${skill.name} at ${LEVEL_NAME[target]}.`)
      setSkill(null); setText(''); setDate('')
    } catch (err) {
      if (err instanceof ApiError && Object.keys(err.fieldErrors).length) setErrors(err.fieldErrors)
      else toast(err instanceof ApiError ? err.message : 'Could not save the goal.', 'error')
    }
  }
  async function remove(g: Goal) {
    if (!window.confirm(`Delete your ${g.skill_name} goal with its plan and check-ins?`)) return
    setData(await api.deleteGoal(g.id))
  }

  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_340px]">
      <div>
        {data.length === 0 ? (
          <EmptyState title="No goals yet" text="Pick a skill and the level you want to reach, with a date if you like." />
        ) : (
          <ul className="space-y-4">
            {data.map((g) => (
              <li key={g.id}><GoalCard goal={g} onChange={setData} onDelete={() => remove(g)} /></li>
            ))}
          </ul>
        )}
      </div>
      <Card className="h-fit">
        <h2 className="font-semibold">New goal</h2>
        <form onSubmit={save} noValidate className="mt-3 space-y-3">
          <Field label="Skill" error={errors.skill}>
            <Input value={text} onChange={(e) => { setText(e.target.value); setSkill(null) }} placeholder="Search, for example Docker" />
          </Field>
          {found.length > 0 && !skill && (
            <ul className="-mt-1 max-h-40 overflow-auto rounded-lg border border-line text-sm">
              {found.map((s) => (
                <li key={s.id}><button type="button" onClick={() => { setSkill(s); setText(s.name); setFound([]) }} className="w-full px-3 py-1.5 text-left hover:bg-canvas">{s.name}</button></li>
              ))}
            </ul>
          )}
          <Field label="Target level" error={errors.target_level}>
            <Select value={target} onChange={(e) => setTarget(Number(e.target.value))}>
              {[1, 2, 3, 4].map((l) => <option key={l} value={l}>{LEVEL_NAME[l]}</option>)}
            </Select>
          </Field>
          <Field label="Target date (optional)" error={errors.target_date}>
            <Input type="date" value={date} onChange={(e) => setDate(e.target.value)} />
          </Field>
          <Button type="submit" className="w-full">Save goal</Button>
          <p className="text-xs text-muted">You get a step-by-step plan, a check-in every week and reminders before the date. The goal is reached when you change the skill's level to the target in Skills & progress.</p>
        </form>
      </Card>
    </div>
  )
}

// ---------- one goal with its coach (FR-33) ----------
const MOODS: { id: CheckinMood; label: string; tone: string }[] = [
  { id: 'on_track', label: 'On track', tone: 'bg-emerald-50 text-emerald-800 ring-emerald-200' },
  { id: 'stuck', label: 'Stuck', tone: 'bg-amber-50 text-amber-900 ring-amber-200' },
  { id: 'behind', label: 'Behind', tone: 'bg-red-50 text-red-800 ring-red-200' },
]
const PACE_TONE = { on_track: 'text-emerald-700', behind: 'text-amber-800', overdue: 'text-red-700' } as const

function GoalCard({ goal: g, onChange, onDelete }: { goal: Goal; onChange: (goals: Goal[]) => void; onDelete: () => void }) {
  const toast = useToast()
  const [checking, setChecking] = useState(false)
  const [mood, setMood] = useState<CheckinMood | null>(null)
  const [note, setNote] = useState('')
  const [reply, setReply] = useState<{ text: string; date: string | null } | null>(null)
  const [showSteps, setShowSteps] = useState(false)
  const [busy, setBusy] = useState(false)
  const achieved = g.status === 'achieved'
  const percent = g.total_steps ? Math.round((g.done_steps / g.total_steps) * 100) : 0
  const askNow = !achieved && (g.checkin_due || checking)

  async function tick(stepId: number, done: boolean) {
    try { onChange(await api.tickGoalStep(g.id, stepId, done)) }
    catch (err) { toast(err instanceof ApiError ? err.message : 'Could not update the step.', 'error') }
  }
  async function send() {
    if (!mood) return
    setBusy(true)
    try {
      const r = await api.checkIn(g.id, mood, note)
      setReply({ text: r.reply, date: r.suggested_date })
      setMood(null); setNote(''); setChecking(false)
      onChange(r.goals)
    } catch (err) {
      toast(err instanceof ApiError ? err.message : 'Could not save the check-in.', 'error')
    } finally {
      setBusy(false)
    }
  }
  async function moveDate(date: string) {
    try {
      onChange(await api.setGoal({ skill_id: g.skill_id, target_level: g.target_level, target_date: date }))
      setReply(null)
      toast(`Target date moved to ${formatDate(date)}.`)
    } catch (err) {
      toast(err instanceof ApiError ? err.message : 'Could not move the date.', 'error')
    }
  }

  return (
    <Card className={g.checkin_due && !achieved ? 'ring-2 ring-brand-300' : ''}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-semibold">{g.skill_name}</h3>
        <GoalBadge status={g.status} />
      </div>
      <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-muted">
        <span className="inline-flex items-center gap-2"><LevelDots level={g.current_level} target={g.target_level} />
          {g.current_level ? LEVEL_NAME[g.current_level] : 'Not started'} → {LEVEL_NAME[g.target_level]}</span>
        {g.target_date && <span>by {formatDate(g.target_date)}</span>}
        {g.achieved_at && <span>reached {formatDate(g.achieved_at)}</span>}
        <button onClick={onDelete} className="ml-auto text-xs font-semibold text-red-700 hover:underline">Delete</button>
      </div>

      {/* progress and pace */}
      {g.total_steps > 0 && (
        <div className="mt-3">
          <div className="flex items-center justify-between text-xs">
            <span className="font-semibold">{g.done_steps} of {g.total_steps} steps done</span>
            {g.pace_text && <span className={`font-medium ${g.pace ? PACE_TONE[g.pace] : 'text-muted'}`}>{g.pace === 'behind' ? 'Behind: ' : ''}{g.pace_text}</span>}
          </div>
          <div className="mt-1 h-2 overflow-hidden rounded-full bg-slate-100" role="progressbar" aria-valuenow={percent} aria-valuemin={0} aria-valuemax={100} aria-label={`${g.skill_name} goal progress`}>
            <div className={`h-full rounded-full ${achieved ? 'bg-emerald-500' : 'bg-brand-600'}`} style={{ width: `${percent}%` }} />
          </div>
        </div>
      )}

      {/* reached: what it opens up */}
      {achieved && (
        <div className="mt-3 rounded-lg bg-emerald-50 p-3 text-sm ring-1 ring-emerald-200">
          <p className="font-semibold text-emerald-900">Well done, you reached {LEVEL_NAME[g.target_level]} in {g.skill_name}.</p>
          {g.open_listings > 0 ? (
            <>
              <p className="mt-1 text-emerald-900">{g.open_listings} open {g.open_listings === 1 ? 'listing asks' : 'listings ask'} for this skill now:</p>
              <ul className="mt-1 space-y-0.5">
                {g.listings.map((o) => (
                  <li key={o.id}><Link to={`/student/opportunities/${o.id}`} className="font-medium text-brand-700 hover:underline">{o.title}</Link> <span className="text-muted">· {o.company}</span></li>
                ))}
              </ul>
              {g.open_listings > g.listings.length && (
                <Link to={`/student/opportunities?skill_id=${g.skill_id}`} className="mt-1 inline-block text-xs font-semibold text-brand-700 hover:underline">See all {g.open_listings}</Link>
              )}
            </>
          ) : <p className="mt-1 text-emerald-900">No open listing asks for it right now; it already counts in your match scores.</p>}
        </div>
      )}

      {/* next step */}
      {!achieved && g.next_step && (
        <p className="mt-3 text-sm"><span className="font-semibold">Next step:</span> {g.next_step}</p>
      )}

      {/* the coach's last reply */}
      {reply && (
        <div className="mt-3 rounded-lg bg-brand-50 p-3 text-sm ring-1 ring-brand-100" aria-live="polite">
          <p>{reply.text}</p>
          {reply.date && (
            <div className="mt-2 flex flex-wrap gap-2">
              <Button className="!px-3 !py-1.5 text-xs" onClick={() => moveDate(reply.date!)}>Move the date to {formatDate(reply.date)}</Button>
              <Button variant="secondary" className="!px-3 !py-1.5 text-xs" onClick={() => setReply(null)}>Keep my date</Button>
            </div>
          )}
        </div>
      )}

      {/* check-in */}
      {askNow ? (
        <div className="mt-3 rounded-lg border border-line p-3">
          <p className="text-sm font-semibold">{g.checkin_due ? 'Weekly check-in: ' : ''}How is your {g.skill_name} goal going?</p>
          <div role="radiogroup" aria-label="How it is going" className="mt-2 flex flex-wrap gap-2">
            {MOODS.map((m) => (
              <button key={m.id} type="button" role="radio" aria-checked={mood === m.id} onClick={() => setMood(m.id)}
                className={`rounded-full px-3 py-1 text-sm font-semibold ring-1 ${mood === m.id ? m.tone + ' ring-2' : 'bg-white text-muted ring-line hover:text-ink'}`}>
                {m.label}
              </button>
            ))}
          </div>
          <Textarea className="mt-2" rows={2} maxLength={500} value={note} onChange={(e) => setNote(e.target.value)}
            aria-label="Note (optional)" placeholder="Optional: what did you do, or what is blocking you?" />
          <div className="mt-2 flex gap-2">
            <Button className="!px-3 !py-1.5 text-sm" onClick={send} disabled={!mood || busy}>{busy ? 'Saving…' : 'Check in'}</Button>
            {!g.checkin_due && <Button variant="secondary" className="!px-3 !py-1.5 text-sm" onClick={() => setChecking(false)}>Cancel</Button>}
          </div>
        </div>
      ) : !achieved && (
        <p className="mt-3 text-xs text-muted">
          {g.next_checkin && <>Next check-in {formatDate(g.next_checkin)} · </>}
          <button className="font-semibold text-brand-700 hover:underline" onClick={() => { setChecking(true); setReply(null) }}>Check in now</button>
        </p>
      )}

      {/* the plan and the history */}
      <div className="mt-3 flex flex-wrap gap-4 border-t border-line pt-2 text-xs">
        <button className="font-semibold text-brand-700 hover:underline" aria-expanded={showSteps} onClick={() => setShowSteps((v) => !v)}>
          {showSteps ? 'Hide the plan' : 'Show the plan'}
        </button>
        {g.checkins.length > 0 && <span className="text-muted">{g.checkins.length === 5 ? 'Last 5' : g.checkins.length} {g.checkins.length === 1 ? 'check-in' : 'check-ins'}</span>}
      </div>
      {showSteps && (
        <>
          <ol className="mt-2 space-y-2">
            {g.steps.map((st, i) => (
              <li key={st.id} className="flex gap-3">
                <input type="checkbox" checked={st.done} disabled={!st.can_tick || achieved}
                  onChange={(e) => tick(st.id, e.target.checked)}
                  aria-label={`Step ${i + 1}: ${st.title}`} className="mt-1 size-4 shrink-0 accent-brand-600" />
                <div className="min-w-0">
                  <p className={`text-sm font-medium ${st.done ? 'text-muted line-through' : ''}`}>{i + 1}. {st.title}</p>
                  <p className="text-xs text-muted">{st.detail}</p>
                  {st.kind === 'prove' && !st.done && <Link to="/student/cv" className="text-xs font-semibold text-brand-700 hover:underline">Open CV & portfolio</Link>}
                  {st.kind === 'level' && !st.done && <span className="text-xs text-muted"> Ticked for you when you change the level.</span>}
                </div>
              </li>
            ))}
          </ol>
          {g.checkins.length > 0 && (
            <>
              <h4 className="mt-4 text-xs font-semibold uppercase tracking-wide text-muted">Check-ins</h4>
              <ul className="mt-1 space-y-2">
                {g.checkins.map((c) => {
                  const m = MOODS.find((x) => x.id === c.mood)!
                  return (
                    <li key={c.id} className="text-xs">
                      <p><span className={`rounded-full px-2 py-0.5 font-semibold ring-1 ${m.tone}`}>{m.label}</span> <span className="text-muted">{formatDate(c.created_at)}</span></p>
                      {c.note && <p className="mt-1 italic">“{c.note}”</p>}
                      <p className="mt-1 text-muted">{c.reply}</p>
                    </li>
                  )
                })}
              </ul>
            </>
          )}
        </>
      )}
    </Card>
  )
}

// ---------- tab: roadmap (FR-35) ----------
function RoadmapTab() {
  const toast = useToast()
  const careers = useLoad(() => api.careers(), [])
  const road = useLoad(() => api.roadmap(), [])
  if (careers.loading || road.loading) return <Spinner label="Loading roadmap" />
  if (careers.error || road.error || !careers.data || !road.data) return <ErrorBox error={careers.error ?? road.error} onRetry={() => { careers.reload(); road.reload() }} />
  const r: Roadmap = road.data

  async function choose(id: number | null) {
    road.setData(await api.chooseCareer(id))
  }
  async function reached(skillId: number, name: string) {
    try {
      road.setData(await api.reachedRoadmapSkill(skillId))
      toast(`${name} marked as reached. Your skill level was updated.`)
    } catch (err) {
      toast(err instanceof ApiError ? err.message : 'Could not update.', 'error')
    }
  }

  return (
    <>
      <Card>
        <div className="flex flex-wrap items-end gap-3">
          <Field label="Target career">
            <Select value={r.career?.id ?? ''} onChange={(e) => choose(e.target.value ? Number(e.target.value) : null)} className="sm:min-w-72">
              <option value="">Choose a career…</option>
              {careers.data.map((c: Career) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </Select>
          </Field>
          {r.career && (
            <div className="min-w-48 flex-1">
              <div className="flex justify-between text-sm"><span className="font-semibold">{r.progress}% ready</span><span className="text-muted">{r.missing_skills} skills still to learn</span></div>
              <div className="mt-1 h-2 overflow-hidden rounded-full bg-slate-100"><div className="h-full rounded-full bg-brand-600" style={{ width: `${r.progress}%` }} /></div>
            </div>
          )}
        </div>
        {r.career && <p className="mt-3 text-sm text-muted">{r.career.description}</p>}
      </Card>

      {!r.career ? (
        <div className="mt-4"><EmptyState title="Pick a career to get your roadmap" text="SkillBridge compares the skills the career needs with yours and lays out what to learn, in order, with a project for each step." /></div>
      ) : (
        <ol className="mt-4 space-y-4">
          {r.stages.map((s) => {
            const current = s.stage === r.next_stage
            return (
              <li key={s.stage}>
                <Card className={current ? 'ring-2 ring-brand-500' : ''}>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="font-semibold">
                      <span className={`mr-2 inline-grid size-6 place-items-center rounded-full text-xs ${s.done ? 'bg-emerald-600 text-white' : current ? 'bg-brand-600 text-white' : 'bg-slate-200 text-slate-700'}`}>{s.done ? '✓' : s.stage}</span>
                      Milestone {s.stage}: {s.title}
                    </h3>
                    <span className="text-sm text-muted">{s.met} of {s.total} skills reached{current ? ' · you are here' : ''}</span>
                  </div>
                  <ul className="mt-3 divide-y divide-line">
                    {s.skills.map((k) => (
                      <li key={k.skill_id} className="flex flex-wrap items-center gap-x-3 gap-y-1 py-2 text-sm">
                        <span className="min-w-36 flex-1 font-medium">{k.name}</span>
                        <span className="inline-flex items-center gap-2 text-muted"><LevelDots level={k.your_level} target={k.target_level} />{LEVEL_NAME[k.target_level]}</span>
                        <GapBadge status={k.status} />
                        {k.status !== 'met' && (
                          <button onClick={() => reached(k.skill_id, k.name)} className="text-xs font-semibold text-brand-700 hover:underline">I've reached this</button>
                        )}
                      </li>
                    ))}
                  </ul>
                  {s.projects.map((p) => (
                    <div key={p.title} className="mt-3 rounded-lg bg-canvas p-3 text-sm">
                      <p className="text-xs font-semibold uppercase tracking-wide text-muted">Project to show these skills</p>
                      <p className="mt-1 font-semibold">{p.title}</p>
                      <p className="mt-0.5 text-muted">{p.description}</p>
                      <Link to="/student/cv" className="mt-1 inline-block text-xs font-semibold text-brand-700 hover:underline">Done it? Add it to your CV</Link>
                    </div>
                  ))}
                </Card>
              </li>
            )
          })}
        </ol>
      )}
    </>
  )
}

// ---------- tab: target internships (FR-34) ----------
function TargetsTab() {
  const toast = useToast()
  const { data, error, loading, reload } = useLoad(() => api.targetSkills(), [])
  if (loading) return <Spinner label="Comparing with your target internships" />
  if (error || !data) return <ErrorBox error={error} onRetry={reload} />
  if (data.listing_count === 0)
    return data.has_skills ? (
      <EmptyState title="No current openings match your skills" text="None of the open opportunities asks for your skills right now. When one is posted, or when you apply to one, its required skills will show here." />
    ) : (
      <EmptyState title="No target internships yet" text="Add your skills or apply to opportunities; the skills your target internships require will show here." />
    )

  async function goal(skillId: number, name: string, level: number) {
    try {
      await api.setGoal({ skill_id: skillId, target_level: level, target_date: null })
      toast(`Goal set: ${name} at ${LEVEL_NAME[level]}.`)
    } catch (err) {
      toast(err instanceof ApiError ? err.message : 'Could not set the goal.', 'error')
    }
  }
  return (
    <Card>
      <p className="text-sm text-muted">
        Skills required by your <span className="font-semibold text-ink">{data.listing_count}</span> target internships (the open ones you applied to, plus your best matches). Gaps come first.
      </p>
      <ul className="mt-3 divide-y divide-line">
        {data.skills.map((s) => (
          <li key={s.skill_id} className="flex flex-wrap items-center gap-x-3 gap-y-1 py-2.5 text-sm">
            <span className="min-w-36 flex-1">
              <span className="font-medium">{s.name}</span>
              <span className="block text-xs text-muted" title={s.listings.join(', ')}>needed by {s.needed_by} of {data.listing_count}</span>
            </span>
            <span className="inline-flex items-center gap-2 text-muted"><LevelDots level={s.your_level} target={s.required_level} />{s.required_level > 1 ? `${LEVEL_NAME[s.required_level]}+` : 'Any level'}</span>
            <GapBadge status={s.status} />
            {s.status !== 'met' && (
              <button onClick={() => goal(s.skill_id, s.name, Math.max(s.required_level, (s.your_level ?? 0) + 1))} className="text-xs font-semibold text-brand-700 hover:underline">Set a goal</button>
            )}
          </li>
        ))}
      </ul>
    </Card>
  )
}
