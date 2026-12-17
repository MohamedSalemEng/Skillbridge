import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { api, type Application } from './api'
import { ToastProvider } from './components/toast'
import WriteReview from './pages/student/WriteReview'

const base: Application = {
  id: 3, opportunity_id: 9, title: 'Frontend Developer Intern', company_name: 'NileTech', type: 'internship',
  status: 'accepted', created_at: '2026-10-01T10:00:00Z', review_state: 'open', review_opens_on: '2026-11-01', my_rating: null,
}

function show(app: Application) {
  vi.spyOn(api, 'myApplications').mockResolvedValue([app])
  render(
    <ToastProvider>
      <MemoryRouter initialEntries={['/student/applications/3/review']}>
        <Routes>
          <Route path="/student/applications/:id/review" element={<WriteReview />} />
          <Route path="/student/applications" element={<p>applications page</p>} />
        </Routes>
      </MemoryRouter>
    </ToastProvider>,
  )
}

afterEach(() => vi.restoreAllMocks())

describe('write a workplace review', () => {
  it('checks the form before sending, then publishes', async () => {
    show(base)
    fireEvent.click(await screen.findByRole('button', { name: 'Publish review' }))
    expect(screen.getByText('Choose a rating from 1 to 5 stars')).toBeInTheDocument()
    expect(screen.getByText('Choose yes or no')).toBeInTheDocument()
    expect(screen.getByText('Write at least 20 characters')).toBeInTheDocument()

    const send = vi.spyOn(api, 'writeReview').mockResolvedValue({} as never)
    fireEvent.click(screen.getByRole('radio', { name: /4 stars/ }))
    fireEvent.click(screen.getByRole('button', { name: 'Yes' }))
    fireEvent.change(screen.getByRole('textbox'), { target: { value: 'Great mentors and real work every day.' } })
    fireEvent.click(screen.getByRole('button', { name: 'Publish review' }))
    await waitFor(() => expect(send).toHaveBeenCalledWith({
      application_id: 3, rating: 4, would_recommend: true, comment: 'Great mentors and real work every day.',
    }))
    expect(await screen.findByText('applications page')).toBeInTheDocument()
  })

  it('explains when the review is not open yet', async () => {
    show({ ...base, review_state: 'waiting', review_opens_on: '2027-01-10' })
    expect(await screen.findByText(/after your first 30 days/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Publish review' })).not.toBeInTheDocument()
  })
})
