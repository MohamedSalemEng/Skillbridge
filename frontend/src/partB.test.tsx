import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { api, type Comparison, type Interview, type Match } from './api'
import { NotificationBell } from './components/NotificationBell'
import { ToastProvider } from './components/toast'
import Compare from './pages/employer/Compare'
import Interviews from './pages/Interviews'

afterEach(() => vi.restoreAllMocks())

const match = (score: number): Match => ({ score, matched: [], partial: [], missing: [], matched_weight: 0, total_weight: 8, explanation: '' })
const inDays = (d: number) => new Date(Date.now() + d * 86_400_000).toISOString()

describe('candidate comparison', () => {
  const data: Comparison = {
    required: [{ skill_id: 1, name: 'Python', weight: 5, min_level: 3 }, { skill_id: 2, name: 'SQL', weight: 3, min_level: 1 }],
    candidates: [
      { application_id: 10, full_name: 'Mariam Adel', university: 'Cairo University', major: 'CS', graduation_year: 2027, status: 'under_review',
        match: match(100), levels: { '1': 3, '2': 2 }, other_skills: ['Git'], projects: [{ title: 'Course API', detail: 'FastAPI' }],
        experience: [], certificates: [], feedback: [], interview: null },
      { application_id: 11, full_name: 'Youssef Samir', university: null, major: null, graduation_year: null, status: 'pending',
        match: match(42), levels: { '1': 1, '2': null }, other_skills: [], projects: [], experience: [], certificates: [],
        feedback: [{ company_name: 'DataWave', rating: 5, would_rehire: true, strengths: 'Delivered every milestone.' }], interview: null },
    ],
  }

  it('lines the candidates up skill by skill and marks the strongest', async () => {
    vi.spyOn(api, 'compare').mockResolvedValue(data)
    vi.spyOn(api, 'myListing').mockResolvedValue({ title: 'Backend Intern' } as never)
    render(
      <MemoryRouter initialEntries={['/c?listing=7&ids=10,11']}>
        <Routes><Route path="/c" element={<Compare />} /></Routes>
      </MemoryRouter>,
    )
    const python = (await screen.findByRole('rowheader', { name: /Python/ })).closest('tr')!
    const [first, second] = within(python).getAllByRole('cell')
    expect(first).toHaveTextContent('✓ Advanced')
    expect(second).toHaveTextContent('◐ Beginner')
    expect(within(python).getAllByText('▲ Best')).toHaveLength(1)
    const sql = screen.getByRole('rowheader', { name: /SQL/ }).closest('tr')!
    expect(within(sql).getByText(/Missing/)).toBeInTheDocument()
    expect(screen.getByText(/Delivered every milestone/)).toBeInTheDocument()
    expect(api.compare).toHaveBeenCalledWith(7, [10, 11])
  })

  it('asks for at least two applicants', () => {
    render(
      <MemoryRouter initialEntries={['/c?listing=7&ids=10']}>
        <Routes><Route path="/c" element={<Compare />} /></Routes>
      </MemoryRouter>,
    )
    expect(screen.getByText('Choose at least two applicants')).toBeInTheDocument()
  })
})

describe('interviews', () => {
  const invitation: Interview = {
    id: 5, application_id: 10, opportunity_id: 7, opportunity_title: 'Backend Intern', company_name: 'NileTech', student_name: 'Mariam Adel',
    mode: 'online', location: 'https://meet.example.com/x', duration_minutes: 45, note: null, status: 'proposed', scheduled_at: null,
    slots: [{ id: 1, starts_at: inDays(-1) }, { id: 2, starts_at: inDays(3) }],
    events: [{ actor: 'employer', action: 'invited', detail: '2 time slot(s) offered', created_at: inDays(-2) }],
    created_at: inDays(-2),
  }

  function show(viewer: 'student' | 'employer', items: Interview[]) {
    vi.spyOn(api, 'interviews').mockResolvedValue(items)
    render(<ToastProvider><MemoryRouter><Interviews viewer={viewer} /></MemoryRouter></ToastProvider>)
  }

  it('lets the student confirm one of the future times', async () => {
    const confirm = vi.spyOn(api, 'confirmInterview').mockResolvedValue({ ...invitation, status: 'confirmed' })
    show('student', [invitation])
    expect(await screen.findByRole('heading', { name: /Choose a time/ })).toBeInTheDocument()
    const radios = screen.getAllByRole('radio')
    expect(radios[0]).toBeDisabled() // that time has passed
    const button = screen.getByRole('button', { name: 'Confirm time' })
    expect(button).toBeDisabled()
    fireEvent.click(radios[1])
    fireEvent.click(button)
    await waitFor(() => expect(confirm).toHaveBeenCalledWith(5, 2))
  })

  it('shows the employer what the student asked and the history', async () => {
    show('employer', [{
      ...invitation, status: 'reschedule_requested',
      events: [...invitation.events, { actor: 'student', action: 'reschedule_requested', detail: 'I have an exam that week.', created_at: inDays(-1) }],
    }])
    expect(await screen.findByRole('heading', { name: /Needs your action/ })).toBeInTheDocument()
    expect(screen.getByText(/I have an exam that week/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Offer new times' })).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'History (2)' }))
    expect(screen.getByText('Asked for other times')).toBeInTheDocument()
  })
})

describe('notification bell', () => {
  it('shows the unread count and marks an item read when opened', async () => {
    vi.spyOn(api, 'notifications').mockResolvedValue({
      unread: 1, items: [{ id: 3, text: 'NileTech invited you to an interview.', link: '/student/interviews', created_at: inDays(0), read: false }],
    })
    const read = vi.spyOn(api, 'readNotification').mockResolvedValue(undefined)
    render(<MemoryRouter><NotificationBell /></MemoryRouter>)
    const bell = await screen.findByRole('button', { name: 'Notifications, 1 unread' })
    fireEvent.click(bell)
    fireEvent.click(await screen.findByText('NileTech invited you to an interview.'))
    await waitFor(() => expect(read).toHaveBeenCalledWith(3))
  })
})
