import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { api, type Cv } from './api'
import CvDocument from './components/CvDocument'
import { SkillChip } from './components/ui'
import { ToastProvider } from './components/toast'
import PublicPortfolio from './pages/PublicPortfolio'
import MyGrowth from './pages/student/MyGrowth'

const cv: Cv = {
  full_name: 'Mariam Adel', email: 'mariam@test.com', university: 'Cairo University', major: 'Computer Science',
  graduation_year: 2027, summary: 'Become a backend engineer', interests: null,
  skills: [{ name: 'Python', level: 3, level_name: 'Advanced' }, { name: 'SQL', level: 2, level_name: 'Intermediate' }],
  projects: [{ id: 1, title: 'Course API', description: 'REST API', link: null, skills_used: 'FastAPI', start_date: null, end_date: null }],
  certificates: [], experience: [], feedback: [], portfolio_public: true, portfolio_slug: 'abc', uploaded_cv: null,
}

afterEach(() => vi.restoreAllMocks())

describe('CV and portfolio', () => {
  it('groups skills by level and shows the email on the private CV', () => {
    render(<CvDocument cv={cv} />)
    expect(screen.getByRole('heading', { name: 'Mariam Adel' })).toBeInTheDocument()
    expect(screen.getByText('Advanced')).toBeInTheDocument()
    expect(screen.getByText('mariam@test.com')).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Certificates' })).not.toBeInTheDocument() // empty sections hidden
  })

  it('never shows the email on the public portfolio', async () => {
    vi.spyOn(api, 'publicPortfolio').mockResolvedValue({ ...cv, email: null })
    render(<MemoryRouter initialEntries={['/p/abc']}><Routes><Route path="/p/:slug" element={<PublicPortfolio />} /></Routes></MemoryRouter>)
    expect(await screen.findByText('Course API')).toBeInTheDocument()
    expect(screen.queryByText('mariam@test.com')).not.toBeInTheDocument()
  })

  it('explains when a portfolio link is off', async () => {
    vi.spyOn(api, 'publicPortfolio').mockRejectedValue(new Error('404'))
    render(<MemoryRouter initialEntries={['/p/x']}><Routes><Route path="/p/:slug" element={<PublicPortfolio />} /></Routes></MemoryRouter>)
    expect(await screen.findByText('Portfolio not available')).toBeInTheDocument()
  })
})

describe('skill levels', () => {
  it('marks a skill below the required level as partial', () => {
    render(<SkillChip name="SQL" tone="partial" minLevel={3} yourLevel={2} />)
    const chip = screen.getByTitle('You are Intermediate; this needs Advanced')
    expect(chip.textContent).toContain('SQL')
    expect(chip.textContent).toContain('Advanced+')
  })
})

describe('learning goals', () => {
  it('requires a skill from the list before saving', async () => {
    vi.spyOn(api, 'goals').mockResolvedValue([])
    const save = vi.spyOn(api, 'setGoal')
    render(
      <ToastProvider>
        <MemoryRouter initialEntries={['/student/growth?tab=goals']}><Routes><Route path="/student/growth" element={<MyGrowth />} /></Routes></MemoryRouter>
      </ToastProvider>,
    )
    fireEvent.click(await screen.findByRole('button', { name: 'Save goal' }))
    expect(screen.getByText('Choose a skill from the list')).toBeInTheDocument()
    await waitFor(() => expect(save).not.toHaveBeenCalled())
  })
})
