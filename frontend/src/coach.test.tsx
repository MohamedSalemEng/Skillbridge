import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { api, type Cv, type Goal } from './api'
import { AuthProvider } from './auth'
import { ToastProvider } from './components/toast'
import Calendar from './pages/Calendar'
import CvBuilder from './pages/student/CvBuilder'
import MyGrowth from './pages/student/MyGrowth'
import StudentDashboard from './pages/student/Dashboard'

afterEach(() => vi.restoreAllMocks())

const goal: Goal = {
  id: 1, skill_id: 2, skill_name: 'SQL', target_level: 3, target_date: '2027-02-01', current_level: 1, status: 'in_progress',
  achieved_at: null,
  steps: [
    { id: 11, kind: 'learn:2', title: 'Use SQL on your own in small tasks', detail: 'Solve small problems.', done: false, can_tick: true },
    { id: 12, kind: 'level', title: 'Raise SQL to Advanced', detail: 'Change the level.', done: false, can_tick: false },
  ],
  done_steps: 0, total_steps: 2, next_step: 'Use SQL on your own in small tasks', pace: 'behind',
  pace_text: 'About one step every 10 days to finish by the date.', checkin_due: true, next_checkin: '2026-12-20',
  checkins: [], open_listings: 0, listings: [],
}

function growth() {
  return render(
    <ToastProvider>
      <MemoryRouter initialEntries={['/student/growth?tab=goals']}><Routes><Route path="/student/growth" element={<MyGrowth />} /></Routes></MemoryRouter>
    </ToastProvider>,
  )
}

describe('goal coach', () => {
  it('asks for the weekly check-in, answers, and offers a new date when behind', async () => {
    vi.spyOn(api, 'goals').mockResolvedValue([goal])
    const checkIn = vi.spyOn(api, 'checkIn').mockResolvedValue({
      reply: "That's fine. With 2 steps left, one step a week would finish around 04 Jan 2027.",
      suggested_date: '2027-01-04', goals: [{ ...goal, checkin_due: false }],
    })
    const setGoal = vi.spyOn(api, 'setGoal').mockResolvedValue([{ ...goal, checkin_due: false, target_date: '2027-01-04' }])
    growth()
    expect(await screen.findByText('Weekly check-in: How is your SQL goal going?')).toBeInTheDocument()
    expect(screen.getByText('0 of 2 steps done')).toBeInTheDocument()
    expect(screen.getByText(/Behind: About one step every 10 days/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Check in' })).toBeDisabled()        // pick how it is going first

    fireEvent.click(screen.getByRole('radio', { name: 'Behind' }))
    fireEvent.change(screen.getByLabelText('Note (optional)'), { target: { value: 'Exams this week' } })
    fireEvent.click(screen.getByRole('button', { name: 'Check in' }))
    await waitFor(() => expect(checkIn).toHaveBeenCalledWith(1, 'behind', 'Exams this week'))
    expect(await screen.findByText(/one step a week would finish/)).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: /Move the date to/ }))
    await waitFor(() => expect(setGoal).toHaveBeenCalledWith({ skill_id: 2, target_level: 3, target_date: '2027-01-04' }))
  })

  it('ticks steps by hand except the level step', async () => {
    vi.spyOn(api, 'goals').mockResolvedValue([{ ...goal, checkin_due: false }])
    const tick = vi.spyOn(api, 'tickGoalStep').mockResolvedValue([goal])
    growth()
    fireEvent.click(await screen.findByRole('button', { name: 'Show the plan' }))
    expect(screen.getByRole('checkbox', { name: 'Step 2: Raise SQL to Advanced' })).toBeDisabled()
    fireEvent.click(screen.getByRole('checkbox', { name: 'Step 1: Use SQL on your own in small tasks' }))
    await waitFor(() => expect(tick).toHaveBeenCalledWith(1, 11, true))
  })

  it('shows the open listings once the goal is reached', async () => {
    vi.spyOn(api, 'goals').mockResolvedValue([{
      ...goal, status: 'achieved', current_level: 3, achieved_at: '2026-12-21T10:00:00Z', checkin_due: false, pace: null,
      pace_text: null, done_steps: 2, open_listings: 1, listings: [{ id: 7, title: 'Data Analyst Intern', company: 'NileSoft' }],
    }])
    growth()
    expect(await screen.findByText('Well done, you reached Advanced in SQL.')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Data Analyst Intern' })).toHaveAttribute('href', '/student/opportunities/7')
    expect(screen.queryByText(/How is your SQL goal going/)).not.toBeInTheDocument()
  })
})

const cv: Cv = {
  full_name: 'Mariam Adel', email: 'mariam@test.com', university: null, major: null, graduation_year: null, summary: null,
  interests: null, skills: [], projects: [], certificates: [], experience: [], feedback: [], portfolio_public: false,
  portfolio_slug: null, uploaded_cv: { filename: 'Mariam_CV.pdf', size: 120000, uploaded_at: '2026-12-20T09:00:00Z' },
}

describe('CV preview', () => {
  function cvPage() {
    return render(
      <ToastProvider>
        <MemoryRouter initialEntries={['/student/cv?view=preview']}><Routes><Route path="/student/cv" element={<CvBuilder />} /></Routes></MemoryRouter>
      </ToastProvider>,
    )
  }

  it('shows the uploaded PDF when nothing was added in Edit, and can switch', async () => {
    URL.createObjectURL = vi.fn(() => 'blob:cv')
    URL.revokeObjectURL = vi.fn()
    vi.spyOn(api, 'myCv').mockResolvedValue(cv)
    vi.spyOn(api, 'myCvFile').mockResolvedValue(new Blob(['%PDF-1.4']))
    cvPage()
    expect(await screen.findByTitle('Your uploaded CV: Mariam_CV.pdf')).toHaveAttribute('src', 'blob:cv')
    expect(screen.getByRole('radio', { name: 'My uploaded PDF' })).toHaveAttribute('aria-checked', 'true')
    expect(screen.getByRole('button', { name: 'Open my PDF' })).toBeInTheDocument()
    fireEvent.click(screen.getByRole('radio', { name: 'CV built here' }))
    expect(screen.queryByTitle('Your uploaded CV: Mariam_CV.pdf')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Download PDF' })).toBeInTheDocument()
  })

  it('shows the built CV first when Edit has items', async () => {
    vi.spyOn(api, 'myCv').mockResolvedValue({
      ...cv, projects: [{ id: 1, title: 'Course API', description: 'An API', link: null, skills_used: null, start_date: null, end_date: null } as Cv['projects'][number]],
    })
    cvPage()
    expect(await screen.findByRole('radio', { name: 'CV built here' })).toHaveAttribute('aria-checked', 'true')
    expect(screen.queryByTitle('Your uploaded CV: Mariam_CV.pdf')).not.toBeInTheDocument()
  })
})

describe('Google Calendar', () => {
  it('creates a private link and warns while the site runs on localhost', async () => {
    vi.spyOn(api, 'calendar').mockResolvedValue([])
    vi.spyOn(api, 'calendarFeed').mockResolvedValue({ enabled: false, url: null, webcal_url: null, google_url: null, public: false })
    const make = vi.spyOn(api, 'makeCalendarFeed').mockResolvedValue({
      enabled: true, url: 'http://localhost:5173/api/calendar/feed/abc.ics', webcal_url: 'webcal://localhost:5173/api/calendar/feed/abc.ics',
      google_url: 'https://calendar.google.com/calendar/r?cid=webcal%3A%2F%2Flocalhost', public: false,
    })
    render(<ToastProvider><MemoryRouter><Calendar viewer="student" /></MemoryRouter></ToastProvider>)
    fireEvent.click(await screen.findByRole('button', { name: 'Add to Google Calendar' }))
    fireEvent.click(await screen.findByRole('button', { name: 'Create my calendar link' }))
    await waitFor(() => expect(make).toHaveBeenCalled())
    expect(await screen.findByLabelText('Your private calendar link')).toHaveValue('http://localhost:5173/api/calendar/feed/abc.ics')
    expect(screen.getByRole('link', { name: 'Open Google Calendar ↗' })).toHaveAttribute('href', expect.stringContaining('calendar.google.com'))
    expect(screen.getByRole('note')).toHaveTextContent('Google cannot reach the link yet')
  })
})

describe('student dashboard', () => {
  it('says no openings match when the student has skills but nothing fits', async () => {
    vi.spyOn(api, 'studentDashboard').mockResolvedValue({
      completeness: 80, completeness_missing: [], has_skills: true, recommended: [],
      application_counts: { pending: 0, shortlisted: 0, accepted: 0, rejected: 0 }, in_demand_skills: [],
      my_skills: [{ name: 'Figma', level: 3, listings: 0 }], open_listing_count: 4,
    })
    render(<AuthProvider><ToastProvider><MemoryRouter><StudentDashboard /></MemoryRouter></ToastProvider></AuthProvider>)
    expect(await screen.findByText('No current openings match your skills')).toBeInTheDocument()
    expect(screen.queryByText(/Add more skills/)).not.toBeInTheDocument()
    expect(screen.queryByText('Under review')).not.toBeInTheDocument()
  })
})
