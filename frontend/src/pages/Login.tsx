import { useState, type FormEvent } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { ApiError } from '../api'
import { HOME, useAuth } from '../auth'
import { Logo } from '../components/Layout'
import { Button, Card, Field, Input } from '../components/ui'
import { isAdminSite } from '../site'
import { ResendLink } from './auth/EmailPages'

export default function Login() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const notice = (useLocation().state as { notice?: string } | null)?.notice
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [unverified, setUnverified] = useState(false)
  const [busy, setBusy] = useState(false)

  async function submit(e: FormEvent) {
    e.preventDefault()
    if (!email.trim() || !password) {
      setError('Enter your email and password.')
      return
    }
    setBusy(true)
    setError(null)
    setUnverified(false)
    try {
      const role = await login(email, password)
      navigate(HOME[role], { replace: true })
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Something went wrong. Try again.')
      setUnverified(err instanceof ApiError && err.status === 403 && err.message.startsWith('Verify'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="grid min-h-screen place-items-center px-4">
      <div className="w-full max-w-sm">
        <div className="mb-6 flex justify-center">
          <Logo />
        </div>
        <Card>
          <h1 className="text-xl font-bold">{isAdminSite() ? 'Administrator log in' : 'Log in'}</h1>
          {notice && <p role="status" className="mt-3 rounded-lg bg-brand-50 px-3 py-2 text-sm text-brand-900">{notice}</p>}
          {error && <p role="alert" className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-800">{error}</p>}
          {unverified && <div className="mt-3"><ResendLink email={email} /></div>}
          <form onSubmit={submit} noValidate className="mt-4 space-y-4">
            <Field label="Email">
              <Input type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} />
            </Field>
            <Field label="Password">
              <Input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
            </Field>
            <Button type="submit" disabled={busy} className="w-full">
              {busy ? 'Logging in…' : 'Log in'}
            </Button>
          </form>
          <p className="mt-4 text-center text-sm">
            <Link to="/forgot-password" className="font-semibold text-brand-700 hover:underline">Forgot password?</Link>
          </p>
        </Card>
        {!isAdminSite() && (
          <p className="mt-4 text-center text-sm text-muted">
            New here?{' '}
            <Link to="/register" className="font-semibold text-brand-700 hover:underline">
              Create an account
            </Link>
          </p>
        )}
      </div>
    </div>
  )
}
