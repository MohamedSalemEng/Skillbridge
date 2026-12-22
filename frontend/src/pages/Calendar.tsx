import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { ApiError, api, type CalendarEvent, type CalendarFeed, type CalendarKind } from '../api'
import { useToast } from '../components/toast'
import { Button, ErrorBox, Modal, PageHeader, Spinner, useLoad } from '../components/ui'

type Viewer = 'student' | 'employer'
type View = 'month' | 'agenda'

/** Colours and labels per kind of event; the same set is used for the legend filters. */
const KIND: Record<CalendarKind, { label: string; pill: string; dot: string }> = {
  interview: { label: 'Interviews', pill: 'bg-brand-600 text-white', dot: 'bg-brand-600' },
  interview_option: { label: 'Offered times', pill: 'border border-dashed border-brand-500 bg-brand-50 text-brand-800', dot: 'border-2 border-dashed border-brand-600 bg-white' },
  deadline: { label: 'Deadlines', pill: 'bg-amber-100 text-amber-900', dot: 'bg-amber-500' },
  placement_start: { label: 'Placement starts', pill: 'bg-emerald-100 text-emerald-900', dot: 'bg-emerald-500' },
  placement_end: { label: 'Placement ends', pill: 'bg-sky-100 text-sky-900', dot: 'bg-sky-500' },
  review_opens: { label: 'Reviews open', pill: 'bg-violet-100 text-violet-900', dot: 'bg-violet-500' },
  goal: { label: 'Learning goals', pill: 'bg-rose-100 text-rose-900', dot: 'bg-rose-500' },
  goal_checkin: { label: 'Goal check-ins', pill: 'border border-rose-300 bg-white text-rose-900', dot: 'border-2 border-rose-500 bg-white' },
}
const ONE: Record<CalendarKind, string> = {
  interview: 'Interview', interview_option: 'Offered interview time', deadline: 'Application deadline', placement_start: 'Placement start',
  placement_end: 'Placement end', review_opens: 'Workplace review', goal: 'Learning goal', goal_checkin: 'Goal check-in',
}
const KINDS: Record<Viewer, CalendarKind[]> = {
  student: ['interview', 'interview_option', 'deadline', 'placement_start', 'placement_end', 'review_opens', 'goal', 'goal_checkin'],
  employer: ['interview', 'interview_option', 'deadline', 'placement_start', 'placement_end'],
}
const WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']

// ---------- dates (local time, no library) ----------
const pad = (n: number) => String(n).padStart(2, '0')
export const isoDay = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
const addDays = (d: Date, n: number) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n)
const fromIso = (s: string) => { const [y, m, d] = s.split('-').map(Number); return new Date(y, m - 1, d) }
/** The 6 weeks shown for a month, starting on the Monday on or before the 1st. */
function monthGrid(month: Date): Date[] {
  const first = new Date(month.getFullYear(), month.getMonth(), 1)
  const start = addDays(first, -((first.getDay() + 6) % 7))
  return Array.from({ length: 42 }, (_, i) => addDays(start, i))
}
/** The day an event belongs to in the viewer's own time zone. */
export const localDay = (e: CalendarEvent) => (e.all_day || !e.starts_at ? e.day : isoDay(new Date(e.starts_at)))
const clock = (iso: string) => new Date(iso).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })
const longDay = (d: Date) => d.toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long' })

/** FR-47, UC-46: one calendar for everything with a date; FR-48, UC-47: download it as an .ics file. */
export default function Calendar({ viewer }: { viewer: Viewer }) {
  const toast = useToast()
  const today = isoDay(new Date())
  const [month, setMonth] = useState(() => { const d = new Date(); return new Date(d.getFullYear(), d.getMonth(), 1) })
  const [view, setView] = useState<View>('month')
  const [hidden, setHidden] = useState<CalendarKind[]>([])
  const [selected, setSelected] = useState<string>(today)
  const [open, setOpen] = useState<CalendarEvent | null>(null)
  const [downloading, setDownloading] = useState(false)
  const [sync, setSync] = useState(false)

  const grid = useMemo(() => monthGrid(month), [month])
  const from = isoDay(grid[0])
  const to = isoDay(grid[41])
  const { data, error, loading, reload } = useLoad(() => api.calendar(from, to), [from, to])

  const byDay = useMemo(() => {
    const map = new Map<string, CalendarEvent[]>()
    for (const e of data ?? []) {
      if (hidden.includes(e.kind)) continue
      const k = localDay(e)
      map.set(k, [...(map.get(k) ?? []), e])
    }
    for (const list of map.values()) list.sort((a, b) => Number(!a.all_day) - Number(!b.all_day) || (a.starts_at ?? '').localeCompare(b.starts_at ?? ''))
    return map
  }, [data, hidden])

  const monthName = month.toLocaleDateString('en-GB', { month: 'long', year: 'numeric' })
  const go = (delta: number) => setMonth((m) => new Date(m.getFullYear(), m.getMonth() + delta, 1))
  const goToday = () => { const d = new Date(); setMonth(new Date(d.getFullYear(), d.getMonth(), 1)); setSelected(today) }
  const toggle = (k: CalendarKind) => setHidden((h) => (h.includes(k) ? h.filter((x) => x !== k) : [...h, k]))

  async function download() {
    setDownloading(true)
    try {
      const blob = await api.calendarFile()
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = 'skillbridge.ics'
      a.click()
      URL.revokeObjectURL(url)
      toast('Calendar downloaded. Open the file to add the events to your calendar app.')
    } catch (err) {
      toast(err instanceof ApiError ? err.message : 'Could not download the calendar.', 'error')
    } finally {
      setDownloading(false)
    }
  }

  const monthDays = grid.filter((d) => d.getMonth() === month.getMonth())
  const agendaDays = monthDays.map(isoDay).filter((d) => byDay.has(d))
  const selectedEvents = byDay.get(selected) ?? []
  const upcoming = [...byDay.entries()]
    .filter(([k]) => k > selected && k >= today)
    .sort(([a], [b]) => a.localeCompare(b))
    .flatMap(([, list]) => list)
    .slice(0, 5)

  return (
    <>
      <PageHeader
        title="Calendar"
        subtitle={viewer === 'student' ? 'Interviews, application deadlines, placements and your learning goals in one place.' : 'Interviews, listing deadlines and the placements of the students you accepted.'}
        action={
          <div className="flex flex-wrap gap-2">
            <Button onClick={() => setSync(true)}>Add to Google Calendar</Button>
            <Button variant="secondary" onClick={download} disabled={downloading} title="A one-time copy for Google Calendar, Outlook or Apple Calendar">
              {downloading ? 'Preparing…' : 'Download .ics'}
            </Button>
          </div>
        }
      />
      {sync && <CalendarSync onClose={() => setSync(false)} />}

      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Button variant="secondary" className="!px-3" onClick={() => go(-1)} aria-label="Previous month">‹</Button>
          <Button variant="secondary" onClick={goToday}>Today</Button>
          <Button variant="secondary" className="!px-3" onClick={() => go(1)} aria-label="Next month">›</Button>
          <h2 className="ml-2 text-lg font-bold" aria-live="polite">{monthName}</h2>
        </div>
        <div role="tablist" aria-label="View" className="inline-flex rounded-lg border border-line bg-white p-0.5">
          {(['month', 'agenda'] as View[]).map((v) => (
            <button key={v} role="tab" aria-selected={view === v} onClick={() => setView(v)}
              className={`rounded-md px-3 py-1.5 text-sm font-medium ${view === v ? 'bg-brand-600 text-white' : 'text-muted hover:text-ink'}`}>
              {v === 'month' ? 'Month' : 'Agenda'}
            </button>
          ))}
        </div>
      </div>

      <div className="mb-4 flex flex-wrap gap-1.5" aria-label="Show event types">
        {KINDS[viewer].map((k) => {
          const on = !hidden.includes(k)
          return (
            <button key={k} type="button" aria-pressed={on} onClick={() => toggle(k)}
              className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium ${on ? 'border-line bg-white text-ink' : 'border-dashed border-line bg-transparent text-muted line-through'}`}>
              <span aria-hidden className={`size-2 rounded-full ${KIND[k].dot}`} />
              {KIND[k].label}
            </button>
          )
        })}
      </div>

      {loading && !data ? (
        <Spinner label="Loading calendar" />
      ) : error ? (
        <ErrorBox error={error} onRetry={reload} />
      ) : view === 'month' ? (
        <div className="grid gap-4 lg:grid-cols-[1fr_18rem]">
          <div className="overflow-hidden rounded-xl border border-line bg-white">
            <div className="grid grid-cols-7 border-b border-line bg-canvas text-center text-xs font-semibold uppercase tracking-wide text-muted">
              {WEEKDAYS.map((w) => <div key={w} className="py-2">{w}</div>)}
            </div>
            <div className="grid grid-cols-7" role="grid" aria-label={monthName}>
              {grid.map((d) => {
                const key = isoDay(d)
                const evs = byDay.get(key) ?? []
                const inMonth = d.getMonth() === month.getMonth()
                const isToday = key === today
                const isSel = key === selected
                return (
                  <div key={key} role="gridcell" aria-selected={isSel}
                    onClick={() => setSelected(key)}
                    className={`min-h-[4.5rem] cursor-pointer border-b border-r border-line p-1 text-left sm:min-h-[6.5rem] sm:p-1.5 [&:nth-child(7n)]:border-r-0 ${inMonth ? '' : 'bg-canvas/60 text-muted'} ${isSel ? 'ring-2 ring-inset ring-brand-500' : 'hover:bg-canvas/70'}`}>
                    <span className={`inline-grid size-6 place-items-center rounded-full text-xs font-semibold ${isToday ? 'bg-brand-600 text-white' : ''}`}
                      aria-label={`${longDay(d)}${evs.length ? `, ${evs.length} ${evs.length === 1 ? 'event' : 'events'}` : ''}`}>
                      {d.getDate()}
                    </span>
                    {/* phones: dots; wider screens: labelled pills */}
                    <div className="mt-1 flex flex-wrap gap-0.5 sm:hidden">
                      {evs.slice(0, 4).map((e) => <span key={e.id} className={`size-1.5 rounded-full ${KIND[e.kind].dot}`} />)}
                    </div>
                    <ul className="mt-0.5 hidden space-y-0.5 sm:block">
                      {evs.slice(0, 3).map((e) => (
                        <li key={e.id}>
                          <button type="button" onClick={(ev) => { ev.stopPropagation(); setSelected(key); setOpen(e) }}
                            className={`block w-full truncate rounded px-1.5 py-0.5 text-left text-[11px] font-medium leading-tight ${KIND[e.kind].pill} ${e.done ? 'opacity-60 line-through' : ''}`}
                            title={e.title}>
                            {!e.all_day && e.starts_at && <span className="tabular-nums">{clock(e.starts_at)} </span>}
                            {shortTitle(e)}
                          </button>
                        </li>
                      ))}
                      {evs.length > 3 && <li className="px-1 text-[11px] font-medium text-muted">+{evs.length - 3} more</li>}
                    </ul>
                  </div>
                )
              })}
            </div>
          </div>

          <aside className="rounded-xl border border-line bg-white p-4" aria-live="polite">
            <h3 className="font-semibold">{longDay(fromIso(selected))}</h3>
            {selectedEvents.length === 0 ? (
              <p className="mt-2 text-sm text-muted">Nothing on this day.</p>
            ) : (
              <ul className="mt-3 space-y-2">
                {selectedEvents.map((e) => <EventRow key={e.id} e={e} onOpen={setOpen} />)}
              </ul>
            )}
            {upcoming.length > 0 && (
              <>
                <h3 className="mt-6 text-sm font-semibold text-muted">Coming up</h3>
                <ul className="mt-2 space-y-2">
                  {upcoming.map((e) => (
                    <li key={e.id}>
                      <button type="button" onClick={() => { setSelected(localDay(e)); setOpen(e) }} className="flex w-full items-start gap-2 text-left text-sm hover:underline">
                        <span aria-hidden className={`mt-1.5 size-2 shrink-0 rounded-full ${KIND[e.kind].dot}`} />
                        <span className="min-w-0">
                          <span className="block truncate font-medium">{e.title}</span>
                          <span className="block text-xs text-muted">{fromIso(localDay(e)).toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' })}{!e.all_day && e.starts_at ? `, ${clock(e.starts_at)}` : ''}</span>
                        </span>
                      </button>
                    </li>
                  ))}
                </ul>
              </>
            )}
          </aside>
        </div>
      ) : agendaDays.length === 0 ? (
        <div className="rounded-xl border border-dashed border-line bg-white px-6 py-12 text-center">
          <p className="font-semibold">Nothing in {monthName}</p>
          <p className="mt-1 text-sm text-muted">Use › to look at the next month{hidden.length ? ', or show the hidden event types' : ''}.</p>
        </div>
      ) : (
        <ol className="space-y-5">
          {agendaDays.map((k) => (
            <li key={k} className={k < today ? 'opacity-60' : ''}>
              <h3 className="mb-2 flex items-baseline gap-2 text-sm font-semibold">
                {longDay(fromIso(k))}
                {k === today && <span className="rounded-full bg-brand-600 px-2 py-0.5 text-xs text-white">Today</span>}
              </h3>
              <ul className="space-y-2">
                {byDay.get(k)!.map((e) => <EventRow key={e.id} e={e} onOpen={setOpen} />)}
              </ul>
            </li>
          ))}
        </ol>
      )}

      {open && (
        <Modal title={open.title} onClose={() => setOpen(null)}>
          <dl className="grid grid-cols-[6rem_1fr] gap-x-3 gap-y-2 text-sm">
            <dt className="text-muted">When</dt>
            <dd>
              {longDay(fromIso(localDay(open)))}
              {!open.all_day && open.starts_at && <>, {clock(open.starts_at)}{open.ends_at && `–${clock(open.ends_at)}`}</>}
            </dd>
            <dt className="text-muted">Type</dt>
            <dd className="flex items-center gap-1.5"><span aria-hidden className={`size-2 rounded-full ${KIND[open.kind].dot}`} />{ONE[open.kind]}{open.tentative && ' (not confirmed)'}</dd>
            {open.detail && (<><dt className="text-muted">Details</dt><dd>{open.detail}</dd></>)}
            {open.location && (
              <>
                <dt className="text-muted">Where</dt>
                <dd className="min-w-0 break-words">
                  {/^https?:\/\//.test(open.location) ? <a href={open.location} target="_blank" rel="noreferrer" className="text-brand-700 hover:underline">{open.location}</a> : open.location}
                </dd>
              </>
            )}
          </dl>
          {open.link && (
            <div className="mt-5 flex justify-end">
              <Link to={open.link} className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700">
                {openLabel(open.kind)}
              </Link>
            </div>
          )}
        </Modal>
      )}
    </>
  )
}

/** In a small month cell the prefix ("Applications close: ") takes too much room. */
function shortTitle(e: CalendarEvent) {
  return e.title.replace(/^(Interview|Pick a time|Offered time|Applications close|Apply by|Placement starts|Placement ends|Workplace review opens|Goal|Check in): /, (_, p: string) =>
    ({ Interview: '', 'Applications close': 'Closes: ', 'Apply by': 'Apply: ', 'Placement starts': 'Starts: ', 'Placement ends': 'Ends: ', 'Workplace review opens': 'Review: ', 'Pick a time': 'Pick: ', 'Offered time': 'Offered: ' } as Record<string, string>)[p] ?? `${p}: `)
}

function openLabel(kind: CalendarKind) {
  return { interview: 'Open interviews', interview_option: 'Choose a time', deadline: 'Open listing', placement_start: 'Open', placement_end: 'Open', review_opens: 'Open applications', goal: 'Open My growth', goal_checkin: 'Check in now' }[kind]
}

function EventRow({ e, onOpen }: { e: CalendarEvent; onOpen: (e: CalendarEvent) => void }) {
  return (
    <li>
      <button type="button" onClick={() => onOpen(e)} className="flex w-full items-start gap-3 rounded-lg border border-line bg-white px-3 py-2 text-left hover:bg-canvas">
        <span aria-hidden className={`mt-1.5 size-2.5 shrink-0 rounded-full ${KIND[e.kind].dot}`} />
        <span className="w-14 shrink-0 pt-px text-xs font-semibold tabular-nums text-muted">{e.all_day || !e.starts_at ? 'All day' : clock(e.starts_at)}</span>
        <span className="min-w-0">
          <span className={`block text-sm font-medium ${e.done ? 'text-muted line-through' : ''}`}>{e.title}</span>
          {e.detail && <span className="block text-xs text-muted">{e.detail}</span>}
        </span>
        {e.tentative && <span className="ml-auto shrink-0 rounded-full border border-dashed border-brand-500 px-2 py-0.5 text-[11px] font-semibold text-brand-700">Not confirmed</span>}
      </button>
    </li>
  )
}

/** Private feed link: Google Calendar (or Outlook, Apple Calendar) subscribes to it and keeps the events up to date. */
function CalendarSync({ onClose }: { onClose: () => void }) {
  const toast = useToast()
  const [feed, setFeed] = useState<CalendarFeed | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => { api.calendarFeed().then(setFeed, (e) => setError(e instanceof ApiError ? e.message : 'Could not load the feed.')) }, [])

  async function run(action: () => Promise<CalendarFeed>, done: string) {
    setBusy(true)
    try { setFeed(await action()); toast(done) }
    catch (err) { toast(err instanceof ApiError ? err.message : 'Something went wrong.', 'error') }
    finally { setBusy(false) }
  }
  async function copy() {
    if (!feed?.url) return
    try { await navigator.clipboard.writeText(feed.url); toast('Link copied.') }
    catch { toast('Could not copy; select the link and copy it.', 'error') }
  }

  return (
    <Modal title="Add your calendar to Google Calendar" onClose={onClose}>
      {error ? <p className="text-sm text-red-700">{error}</p> : !feed ? <Spinner label="Loading" /> : !feed.enabled ? (
        <div className="space-y-3 text-sm">
          <p>Get a private link that Google Calendar subscribes to. Your interviews, deadlines, placements and goals then show in Google Calendar and stay up to date as they change here.</p>
          <p className="text-muted">Anyone who has the link can see these events, so keep it to yourself. You can replace it or turn it off at any time.</p>
          <Button onClick={() => run(api.makeCalendarFeed, 'Your calendar link is ready.')} disabled={busy}>Create my calendar link</Button>
        </div>
      ) : (
        <div className="space-y-4 text-sm">
          {!feed.public && (
            <p role="note" className="rounded-lg bg-amber-50 p-3 text-amber-900 ring-1 ring-amber-200">
              SkillBridge is running on this computer only (localhost), so Google cannot reach the link yet. It works once the site is online, or through a tunnel with PUBLIC_URL set (see the README). Until then, use Download .ics for a one-time copy.
            </p>
          )}
          <div>
            <label htmlFor="feed-url" className="font-semibold">Your private calendar link</label>
            <div className="mt-1 flex gap-2">
              <input id="feed-url" readOnly value={feed.url ?? ''} onFocus={(e) => e.currentTarget.select()}
                className="min-w-0 flex-1 rounded-lg border border-line bg-canvas px-3 py-2 font-mono text-xs" />
              <Button variant="secondary" onClick={copy}>Copy</Button>
            </div>
          </div>
          <div>
            <p className="font-semibold">Add it to Google Calendar</p>
            <ol className="mt-1 list-decimal space-y-1 pl-5 text-muted">
              <li>Press <span className="font-medium text-ink">Open Google Calendar</span> below and confirm <span className="font-medium text-ink">Add</span>, or</li>
              <li>in Google Calendar choose <span className="font-medium text-ink">Other calendars → + → From URL</span>, paste the link and press <span className="font-medium text-ink">Add calendar</span>.</li>
            </ol>
            <p className="mt-2 text-xs text-muted">Google checks the link for changes every few hours, so a new event can take a while to appear there.</p>
          </div>
          <div className="flex flex-wrap gap-2">
            <a href={feed.google_url ?? '#'} target="_blank" rel="noreferrer"
              className="inline-flex items-center rounded-lg bg-brand-600 px-4 py-2 font-semibold text-white hover:bg-brand-700">Open Google Calendar ↗</a>
            <a href={feed.webcal_url ?? '#'} className="inline-flex items-center rounded-lg px-4 py-2 font-semibold text-brand-700 ring-1 ring-line hover:bg-canvas">Outlook or Apple Calendar</a>
          </div>
          <div className="flex flex-wrap gap-4 border-t border-line pt-3 text-xs">
            <button className="font-semibold text-brand-700 hover:underline" disabled={busy}
              onClick={() => run(api.makeCalendarFeed, 'New link created. The old link no longer works.')}>Replace the link</button>
            <button className="font-semibold text-red-700 hover:underline" disabled={busy}
              onClick={() => run(api.stopCalendarFeed, 'Calendar link turned off.')}>Turn the link off</button>
          </div>
        </div>
      )}
    </Modal>
  )
}
