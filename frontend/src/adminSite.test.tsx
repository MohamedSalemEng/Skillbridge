import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { AuthProvider } from './auth'
import { ToastProvider } from './components/toast'

const site = vi.hoisted(() => ({ admin: false }))
vi.mock('./site', () => ({ isAdminSite: () => site.admin }))

import Login from './pages/Login'

function renderLogin() {
  return render(
    <MemoryRouter>
      <AuthProvider>
        <ToastProvider>
          <Login />
        </ToastProvider>
      </AuthProvider>
    </MemoryRouter>,
  )
}

beforeEach(() => localStorage.clear())

describe('administrator site', () => {
  it('shows the normal login with a way to register on the main site', () => {
    site.admin = false
    renderLogin()
    expect(screen.getByRole('heading', { name: 'Log in' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Create an account' })).toBeInTheDocument()
  })

  it('shows an administrator login without registration on the admin site', () => {
    site.admin = true
    renderLogin()
    expect(screen.getByRole('heading', { name: 'Administrator log in' })).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Create an account' })).not.toBeInTheDocument()
  })
})
