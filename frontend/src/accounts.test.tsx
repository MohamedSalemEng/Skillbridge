import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, api, type AdminUser } from './api'
import { ToastProvider } from './components/toast'
import AdminUsers from './pages/admin/Users'
import { ForgotPassword, ResetPassword, VerifyEmail } from './pages/auth/EmailPages'

afterEach(() => vi.restoreAllMocks())

const at = (path: string, el: React.ReactNode, route = path.split('?')[0]) =>
  render(
    <ToastProvider>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path={route} element={el} />
          <Route path="/login" element={<p>login page</p>} />
        </Routes>
      </MemoryRouter>
    </ToastProvider>,
  )

describe('email verification and password reset', () => {
  it('verifies the address from the link', async () => {
    const verify = vi.spyOn(api, 'verifyEmail').mockResolvedValue({ message: 'Your email address is verified. You can log in now.' })
    at('/verify-email?token=abc', <VerifyEmail />)
    expect(await screen.findByText(/is verified/)).toBeInTheDocument()
    expect(verify).toHaveBeenCalledTimes(1)
    expect(verify).toHaveBeenCalledWith('abc')
  })

  it('offers a new link when the old one expired', async () => {
    vi.spyOn(api, 'verifyEmail').mockRejectedValue(new ApiError(400, 'This link is invalid or has expired. Ask for a new one.'))
    const resend = vi.spyOn(api, 'resendVerification').mockResolvedValue({ message: 'If the address is registered, a link has been sent.' })
    at('/verify-email?token=old', <VerifyEmail />)
    expect(await screen.findByText(/has expired/)).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText('Email'), 'me@x.com')
    await userEvent.click(screen.getByRole('button', { name: 'Send a new link' }))
    expect(await screen.findByText(/a link has been sent/)).toBeInTheDocument()
    expect(resend).toHaveBeenCalledWith('me@x.com')
  })

  it('shows the same neutral message after Forgot password', async () => {
    vi.spyOn(api, 'authOptions').mockResolvedValue({ dev_mailbox: false, mail_viewer_url: 'http://localhost:8025' })
    vi.spyOn(api, 'forgotPassword').mockResolvedValue({ message: 'If the address is registered, a link has been sent.' })
    at('/forgot-password', <ForgotPassword />)
    await userEvent.click(screen.getByRole('button', { name: 'Send reset link' }))
    expect(screen.getByText('Enter the email address of your account.')).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText(/^Email/), 'me@x.com')
    await userEvent.click(screen.getByRole('button', { name: 'Send reset link' }))
    expect(await screen.findByText(/a link has been sent/)).toBeInTheDocument()
    expect(await screen.findByRole('link', { name: /Open the inbox/ })).toHaveAttribute('href', 'http://localhost:8025')
  })

  it('checks the new password, saves it and returns to log in', async () => {
    const reset = vi.spyOn(api, 'resetPassword').mockResolvedValue({ message: 'Your password has been changed.' })
    at('/reset-password?token=tok', <ResetPassword />)
    await userEvent.type(screen.getByLabelText(/^New password/), 'short')
    await userEvent.click(screen.getByRole('button', { name: 'Save new password' }))
    expect(screen.getByText('Use at least 8 characters.')).toBeInTheDocument()
    await userEvent.clear(screen.getByLabelText(/^New password/))
    await userEvent.type(screen.getByLabelText(/^New password/), 'NewPassw0rd!')
    await userEvent.type(screen.getByLabelText(/^Confirm new password/), 'NewPassw0rd!')
    await userEvent.click(screen.getByRole('button', { name: 'Save new password' }))
    await waitFor(() => expect(reset).toHaveBeenCalledWith('tok', 'NewPassw0rd!', 'NewPassw0rd!'))
    expect(await screen.findByText('login page')).toBeInTheDocument()
  })
})

describe('user administration', () => {
  const user = (over: Partial<AdminUser>): AdminUser => ({
    id: 2, full_name: 'Mariam Adel', email: 'mariam@x.com', role: 'student', company_name: null,
    is_active: true, email_verified: true, created_at: '2026-12-01T10:00:00Z', ...over,
  })

  it('asks before suspending, then reloads; administrators are protected', async () => {
    const list = vi.spyOn(api, 'adminUsers').mockResolvedValue({
      total: 2, page: 1, pages: 1,
      items: [user({}), user({ id: 1, full_name: 'Admin', email: 'admin@x.com', role: 'admin' })],
    })
    const suspend = vi.spyOn(api, 'suspendUser').mockResolvedValue(user({ is_active: false }))
    at('/admin/users', <AdminUsers />)
    const row = (await screen.findByText('Mariam Adel')).closest('tr')!
    expect(within(screen.getByText('Admin').closest('tr')!).getByText('Protected')).toBeInTheDocument()
    fireEvent.click(within(row).getByRole('button', { name: 'Suspend' }))
    const dialog = screen.getByRole('dialog', { name: 'Suspend this account?' })
    expect(suspend).not.toHaveBeenCalled()
    fireEvent.click(within(dialog).getByRole('button', { name: 'Suspend' }))
    await waitFor(() => expect(suspend).toHaveBeenCalledWith(2))
    await waitFor(() => expect(list).toHaveBeenCalledTimes(2))
  })

  it('shows "No users found"', async () => {
    vi.spyOn(api, 'adminUsers').mockResolvedValue({ total: 0, page: 1, pages: 1, items: [] })
    at('/admin/users?q=zzz', <AdminUsers />)
    expect(await screen.findByText('No users found')).toBeInTheDocument()
  })
})
