import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { ApiError, api } from '../../api'
import { Logo } from '../../components/Layout'
import { Button, Card, Field, Input, Spinner } from '../../components/ui'

/** The centred card the login page uses, for the pages around it. */
export function AuthShell({ title, children, footer }: { title: string; children: ReactNode; footer?: ReactNode }) {
  return (
    <div className="grid min-h-screen place-items-center px-4 py-10">
      <div className="w-full max-w-sm">
        <div className="mb-6 flex justify-center"><Logo /></div>
        <Card>
          <h1 className="text-xl font-bold">{title}</h1>
          <div className="mt-3">{children}</div>
        </Card>
        {footer && <div className="mt-4 text-center text-sm text-muted">{footer}</div>}
      </div>
    </div>
  )
}

const Note = ({ tone = 'info', children }: { tone?: 'info' | 'ok' | 'error'; children: ReactNode }) => (
  <p role={tone === 'error' ? 'alert' : 'status'}
    className={`rounded-lg px-3 py-2 text-sm ${tone === 'error' ? 'bg-red-50 text-red-800' : tone === 'ok' ? 'bg-emerald-50 text-emerald-900' : 'bg-brand-50 text-brand-900'}`}>
    {children}
  </p>
)

const backToLogin = <Link to="/login" className="font-semibold text-brand-700 hover:underline">Back to log in</Link>

/** On a local machine: where the emails can be read (Mailpit, or the built-in development mailbox). */
export function DevMailboxHint() {
  const [on, setOn] = useState(false)
  const [viewer, setViewer] = useState<string | null>(null)
  useEffect(() => { api.authOptions().then((o) => { setOn(o.dev_mailbox); setViewer(o.mail_viewer_url) }).catch(() => undefined) }, [])
  if (viewer) {
    return (
      <p className="mt-4 rounded-lg border border-dashed border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-900">
        Running locally: emails are caught by Mailpit.{' '}
        <a href={viewer} target="_blank" rel="noreferrer" className="font-semibold underline">Open the inbox ↗</a>
      </p>
    )
  }
  if (!on) return null
  return (
    <p className="mt-4 rounded-lg border border-dashed border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-900">
      No email server is set up, so emails go to the{' '}
      <Link to="/dev/mailbox" className="font-semibold underline">development mailbox</Link>.
    </p>
  )
}

/** Asks for a new verification link; the answer is the same whether the address exists or not. */
export function ResendLink({ email: initial = '' }: { email?: string }) {
  const [email, setEmail] = useState(initial)
  const [sent, setSent] = useState<string>()
  const [busy, setBusy] = useState(false)
  async function send(e: FormEvent) {
    e.preventDefault()
    if (!email.trim()) return
    setBusy(true)
    try { setSent((await api.resendVerification(email)).message) } catch { setSent('Could not send. Try again in a minute.') }
    setBusy(false)
  }
  return sent ? <Note tone="ok">{sent}</Note> : (
    <form onSubmit={send} className="space-y-3" noValidate>
      {!initial && <Field label="Email"><Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" /></Field>}
      <Button type="submit" variant="secondary" disabled={busy || !email.trim()} className="w-full">{busy ? 'Sending…' : 'Send a new link'}</Button>
    </form>
  )
}

/** After registration (UC-01 → UC-04 step 1). */
export function CheckEmail() {
  const email = (useLocation().state as { email?: string } | null)?.email
  return (
    <AuthShell title="Check your email" footer={backToLogin}>
      <p className="text-sm">
        We sent a link to {email ? <strong>{email}</strong> : 'your email address'}. Open it to confirm the address, then log in.
        The link works for 24 hours.
      </p>
      <p className="mt-4 text-sm text-muted">Nothing arrived? Check your spam folder, or:</p>
      <div className="mt-2"><ResendLink email={email} /></div>
      <DevMailboxHint />
    </AuthShell>
  )
}

/** UC-04 steps 2 to 5: the page the emailed link opens. */
export function VerifyEmail() {
  const [params] = useSearchParams()
  const token = params.get('token') ?? ''
  const [state, setState] = useState<{ ok: boolean; message: string } | null>(null)
  const sent = useRef(false)
  useEffect(() => {
    if (sent.current) return  // StrictMode runs effects twice in development
    sent.current = true
    if (!token) { setState({ ok: false, message: 'This link is incomplete.' }); return }
    api.verifyEmail(token)
      .then((r) => setState({ ok: true, message: r.message }))
      .catch((err) => setState({ ok: false, message: err instanceof ApiError ? err.message : 'Something went wrong. Try again.' }))
  }, [token])

  return (
    <AuthShell title="Confirm your email" footer={state?.ok ? undefined : backToLogin}>
      {!state ? <Spinner label="Checking the link" /> : state.ok ? (
        <>
          <Note tone="ok">{state.message}</Note>
          <Link to="/login" className="mt-4 inline-flex w-full justify-center rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700">Log in</Link>
        </>
      ) : (
        <>
          <Note tone="error">{state.message}</Note>
          <p className="mt-4 text-sm text-muted">Enter your email to get a new link.</p>
          <div className="mt-2"><ResendLink /></div>
        </>
      )}
    </AuthShell>
  )
}

/** UC-05 steps 1 to 3. */
export function ForgotPassword() {
  const [email, setEmail] = useState('')
  const [error, setError] = useState<string>()
  const [done, setDone] = useState<string>()
  const [busy, setBusy] = useState(false)
  async function submit(e: FormEvent) {
    e.preventDefault()
    if (!/^\S+@\S+\.\S+$/.test(email.trim())) return setError('Enter the email address of your account.')
    setBusy(true)
    setError(undefined)
    try { setDone((await api.forgotPassword(email)).message) } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Something went wrong. Try again.')
    }
    setBusy(false)
  }
  return (
    <AuthShell title="Forgot your password?" footer={backToLogin}>
      {done ? (
        <>
          <Note tone="ok">{done}</Note>
          <p className="mt-3 text-sm text-muted">The link works once, for 60 minutes.</p>
          <DevMailboxHint />
        </>
      ) : (
        <form onSubmit={submit} noValidate className="space-y-4">
          <p className="text-sm text-muted">Enter your email address and we will send you a link to choose a new password.</p>
          <Field label="Email" error={error}>
            <Input type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} autoFocus />
          </Field>
          <Button type="submit" disabled={busy} className="w-full">{busy ? 'Sending…' : 'Send reset link'}</Button>
        </form>
      )}
    </AuthShell>
  )
}

/** UC-05 steps 4 to 6. */
export function ResetPassword() {
  const [params] = useSearchParams()
  const token = params.get('token') ?? ''
  const navigate = useNavigate()
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [busy, setBusy] = useState(false)
  async function submit(e: FormEvent) {
    e.preventDefault()
    const found: Record<string, string> = {}
    if (password.length < 8) found.password = 'Use at least 8 characters.'
    else if (password.length > 72) found.password = 'Use at most 72 characters.'
    if (confirm !== password) found.confirm_password = 'The passwords do not match.'
    setErrors(found)
    if (Object.keys(found).length) return
    setBusy(true)
    try {
      const r = await api.resetPassword(token, password, confirm)
      navigate('/login', { replace: true, state: { notice: r.message } })
    } catch (err) {
      if (err instanceof ApiError && Object.keys(err.fieldErrors).length) setErrors(err.fieldErrors)
      else setErrors({ form: err instanceof ApiError ? err.message : 'Something went wrong. Try again.' })
    } finally { setBusy(false) }
  }
  if (!token) {
    return <AuthShell title="Choose a new password" footer={backToLogin}><Note tone="error">This link is incomplete. <Link to="/forgot-password" className="font-semibold underline">Ask for a new one</Link>.</Note></AuthShell>
  }
  return (
    <AuthShell title="Choose a new password" footer={backToLogin}>
      {errors.form && (
        <div className="mb-3"><Note tone="error">{errors.form} <Link to="/forgot-password" className="font-semibold underline">Ask for a new link</Link>.</Note></div>
      )}
      <form onSubmit={submit} noValidate className="space-y-4">
        <Field label="New password" error={errors.password} hint="At least 8 characters">
          <Input type="password" autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} autoFocus />
        </Field>
        <Field label="Confirm new password" error={errors.confirm_password}>
          <Input type="password" autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} />
        </Field>
        <Button type="submit" disabled={busy} className="w-full">{busy ? 'Saving…' : 'Save new password'}</Button>
      </form>
    </AuthShell>
  )
}
