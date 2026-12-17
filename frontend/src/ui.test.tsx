import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { MatchBadge, SkillChip, matchTone } from './components/ui'
import { validateRegistration } from './pages/Register'
import { validateListing } from './pages/employer/ListingForm'

describe('match score display', () => {
  it('picks the tone from the score', () => {
    expect(matchTone(100)).toBe('high')
    expect(matchTone(70)).toBe('high')
    expect(matchTone(69)).toBe('mid')
    expect(matchTone(40)).toBe('mid')
    expect(matchTone(39)).toBe('low')
    expect(matchTone(0)).toBe('low')
  })

  it('shows the percentage and is readable to screen readers', () => {
    render(<MatchBadge score={43} />)
    expect(screen.getByLabelText('Match score 43 percent')).toHaveTextContent('43%')
  })

  it('marks matched and missing skills with text, not only colour', () => {
    render(
      <>
        <SkillChip name="Python" weight={5} tone="have" />
        <SkillChip name="SQL" weight={3} tone="missing" />
      </>,
    )
    expect(screen.getByText(/Python/)).toHaveTextContent('✓ Python')
    expect(screen.getByText(/SQL/)).toHaveTextContent('✕ SQL')
  })
})

describe('registration validation (mirrors FR-01)', () => {
  const valid = { fullName: 'Mariam Adel', email: 'mariam@uni.edu', password: 'Passw0rd!', confirm: 'Passw0rd!', role: 'student' as const, company: '' }

  it('accepts a valid student', () => {
    expect(validateRegistration(valid)).toEqual({})
  })
  it('rejects a short password, a mismatch and a bad email', () => {
    const errors = validateRegistration({ ...valid, password: 'short', confirm: 'different', email: 'nope' })
    expect(Object.keys(errors).sort()).toEqual(['confirm_password', 'email', 'password'])
  })
  it('requires a company name for employers only', () => {
    expect(validateRegistration({ ...valid, role: 'employer' }).company_name).toBeDefined()
    expect(validateRegistration({ ...valid, role: 'employer', company: 'Acme' })).toEqual({})
  })
})

describe('listing validation (mirrors FR-12)', () => {
  const today = new Date(2026, 10, 29)
  const form = { title: 'Intern', location: 'Cairo', duration: '3 months', deadline: '2026-12-31', positions: '2', description: 'Build APIs' }
  const skill = [{ skill_id: 1, name: 'Python', weight: 5, min_level: 1 }]

  it('accepts a complete listing', () => {
    expect(validateListing(form, skill, today)).toEqual({})
  })
  it('rejects today and past deadlines', () => {
    expect(validateListing({ ...form, deadline: '2026-11-29' }, skill, today).deadline).toBeDefined()
    expect(validateListing({ ...form, deadline: '2026-11-01' }, skill, today).deadline).toBeDefined()
  })
  it('rejects a zero or malformed duration', () => {
    for (const d of ['0 months', '0 weeks', 'three months', '3'])
      expect(validateListing({ ...form, duration: d }, skill, today).duration).toBeDefined()
    expect(validateListing({ ...form, duration: '6 weeks' }, skill, today).duration).toBeUndefined()
  })
  it('needs at least one skill and one position', () => {
    expect(validateListing(form, [], today).skills).toBeDefined()
    expect(validateListing({ ...form, positions: '0' }, skill, today).positions).toBeDefined()
  })
})
