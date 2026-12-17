import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { api, type CalendarEvent } from './api'
import { ToastProvider } from './components/toast'
import Calendar, { isoDay, localDay } from './pages/Calendar'

afterEach(() => vi.restoreAllMocks())

const today = new Date()
const day = (offset: number) => isoDay(new Date(today.getFullYear(), today.getMonth(), Math.min(28, today.getDate()) + offset - (today.getDate() > 20 ? 10 : 0)))
const at = (iso: string, h: number) => { const [y, m, d] = iso.split('-').map(Number); return new Date(y, m - 1, d, h).toISOString() }

function ev(over: Partial<CalendarEvent>): CalendarEvent {
  return { id: 'x', kind: 'deadline', title: 'Applications close: Backend Intern', detail: 'NileTech · you applied', all_day: true,
    day: day(0), starts_at: null, ends_at: null, tentative: false, done: false, location: null, link: '/student/opportunities/1', ...over }
}

function show(events: CalendarEvent[]) {
  vi.spyOn(api, 'calendar').mockResolvedValue(events)
  render(<ToastProvider><MemoryRouter><Calendar viewer="student" /></MemoryRouter></ToastProvider>)
}

describe('calendar', () => {
  it('places a timed event on its local day and opens its details', async () => {
    const d = day(2)
    const interview = ev({ id: 'interview-1', kind: 'interview', title: 'Interview: Backend Intern', all_day: false, day: d,
      starts_at: at(d, 14), ends_at: at(d, 15), location: 'https://meet.example.com/x', link: '/student/interviews' })
    expect(localDay(interview)).toBe(d)
    show([interview, ev({ id: 'deadline-1' })])
    const pill = await screen.findByTitle('Interview: Backend Intern')
    expect(pill).toHaveTextContent('14:00 Backend Intern')
    fireEvent.click(pill)
    const dialog = screen.getByRole('dialog')
    expect(within(dialog).getByText(/14:00–15:00/)).toBeInTheDocument()
    expect(within(dialog).getByRole('link', { name: 'Open interviews' })).toHaveAttribute('href', '/student/interviews')
  })

  it('hides an event type from the legend and lists events in the agenda', async () => {
    show([ev({ id: 'deadline-1' }), ev({ id: 'goal-1', kind: 'goal', title: 'Goal: SQL at Advanced', day: day(1), link: '/student/growth' })])
    await screen.findByTitle('Goal: SQL at Advanced')
    fireEvent.click(screen.getByRole('button', { name: 'Deadlines' }))
    expect(screen.queryByTitle('Applications close: Backend Intern')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Deadlines' })).toHaveAttribute('aria-pressed', 'false')
    fireEvent.click(screen.getByRole('tab', { name: 'Agenda' }))
    expect(screen.getByText('Goal: SQL at Advanced')).toBeInTheDocument()
    expect(screen.queryByText('Applications close: Backend Intern')).not.toBeInTheDocument()
  })

  it('downloads the .ics file', async () => {
    const file = vi.spyOn(api, 'calendarFile').mockResolvedValue(new Blob(['BEGIN:VCALENDAR']))
    URL.createObjectURL = vi.fn(() => 'blob:x')
    URL.revokeObjectURL = vi.fn()
    show([])
    fireEvent.click(await screen.findByRole('button', { name: 'Download .ics' }))
    await waitFor(() => expect(file).toHaveBeenCalled())
    expect(await screen.findByText(/Calendar downloaded/)).toBeInTheDocument()
  })
})
