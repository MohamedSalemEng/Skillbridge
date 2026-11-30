import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { AuthProvider } from './auth'
import { PortalLayout } from './components/Layout'
import { ToastProvider } from './components/toast'
import Login from './pages/Login'

function setSession(role: string | null) {
  if (role) localStorage.setItem('skillbridge_auth', JSON.stringify({ token: 't', role, fullName: 'Test User' }))
  else localStorage.removeItem('skillbridge_auth')
}

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>
        <ToastProvider>
          <Routes>
            <Route path="/login" element={<Login />} />
            <Route path="/student" element={<PortalLayout role="student" />}>
              <Route index element={<p>student home</p>} />
            </Route>
            <Route path="/employer" element={<PortalLayout role="employer" />}>
              <Route index element={<p>employer home</p>} />
            </Route>
            <Route path="/admin/listings" element={<p>admin home</p>} />
          </Routes>
        </ToastProvider>
      </AuthProvider>
    </MemoryRouter>,
  )
}

beforeEach(() => localStorage.clear())
afterEach(() => vi.restoreAllMocks())

describe('role-based routing (FR-03)', () => {
  it('sends a visitor to the login screen', () => {
    renderAt('/student')
    expect(screen.getByRole('heading', { name: 'Log in' })).toBeInTheDocument()
  })

  it('lets a student into the student portal', () => {
    setSession('student')
    renderAt('/student')
    expect(screen.getByText('student home')).toBeInTheDocument()
    expect(screen.getByRole('navigation', { name: 'Main' })).toHaveTextContent('Opportunities')
  })

  it('redirects a user of another role to their own home page', () => {
    setSession('employer')
    renderAt('/student')
    expect(screen.getByText('employer home')).toBeInTheDocument()
    expect(screen.queryByText('student home')).not.toBeInTheDocument()
  })

  it('shows only the navigation items of the role', () => {
    setSession('employer')
    renderAt('/employer')
    const nav = screen.getByRole('navigation', { name: 'Main' })
    expect(nav).toHaveTextContent('Post opportunity')
    expect(nav).not.toHaveTextContent('My applications')
  })
})

describe('login form', () => {
  it('asks for both fields before calling the server', async () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch')
    renderAt('/login')
    await userEvent.click(screen.getByRole('button', { name: 'Log in' }))
    expect(screen.getByRole('alert')).toHaveTextContent('Enter your email and password')
    expect(fetchSpy).not.toHaveBeenCalled()
  })

  it('shows the server message for wrong credentials', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(JSON.stringify({ detail: 'Invalid email or password' }), { status: 401, headers: { 'Content-Type': 'application/json' } }),
    )
    renderAt('/login')
    await userEvent.type(screen.getByLabelText('Email'), 'a@b.com')
    await userEvent.type(screen.getByLabelText('Password'), 'wrongpass')
    await userEvent.click(screen.getByRole('button', { name: 'Log in' }))
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('Invalid email or password'))
  })

  it('opens the home page of the role after a successful login', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(JSON.stringify({ access_token: 'jwt', role: 'admin', full_name: 'Admin' }), { status: 200, headers: { 'Content-Type': 'application/json' } }),
    )
    renderAt('/login')
    await userEvent.type(screen.getByLabelText('Email'), 'admin@x.com')
    await userEvent.type(screen.getByLabelText('Password'), 'Passw0rd!')
    await userEvent.click(screen.getByRole('button', { name: 'Log in' }))
    await waitFor(() => expect(screen.getByText('admin home')).toBeInTheDocument())
    expect(JSON.parse(localStorage.getItem('skillbridge_auth')!).role).toBe('admin')
  })
})
