import { render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { api, type FullListing } from './api'
import ListingDetails from './pages/employer/ListingDetails'

const base: FullListing = {
  id: 7, title: 'Backend Intern', company_name: 'Acme', type: 'internship', location: 'Cairo', duration: '3 months',
  deadline: '2027-01-15', positions: 2, description: 'Build APIs.', status: 'pending_approval', removal_reason: null,
  created_at: '2026-11-30T10:00:00Z', reviewed_at: null,
  skills: [{ skill_id: 1, name: 'SQL', weight: 3, min_level: 1, matched: null, partial: false, your_level: null }, { skill_id: 2, name: 'Python', weight: 5, min_level: 1, matched: null, partial: false, your_level: null }],
}

function show(listing: FullListing) {
  vi.spyOn(api, 'myListing').mockResolvedValue(listing)
  render(
    <MemoryRouter initialEntries={['/employer/listings/7']}>
      <Routes><Route path="/employer/listings/:id" element={<ListingDetails />} /></Routes>
    </MemoryRouter>,
  )
}

afterEach(() => vi.restoreAllMocks())

describe('employer listing details', () => {
  it('shows every submitted detail, skills by importance, and Edit while pending', async () => {
    show(base)
    expect(await screen.findByRole('heading', { name: 'Backend Intern' })).toBeInTheDocument()
    for (const text of ['Cairo', '3 months', '2', 'Build APIs.', 'Essential (5/5)', 'Important (3/5)'])
      expect(screen.getByText(text)).toBeInTheDocument()
    const skills = screen.getAllByRole('listitem').map((li) => li.textContent)
    expect(skills[0]).toContain('Python')
    expect(screen.getByRole('link', { name: 'Edit' })).toBeInTheDocument()
  })

  it('hides Edit and shows the reason once removed', async () => {
    show({ ...base, status: 'removed', removal_reason: 'Duplicate listing', reviewed_at: '2026-11-30T12:00:00Z' })
    expect(await screen.findByText(/Reason: Duplicate listing/)).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Edit' })).not.toBeInTheDocument()
  })
})
