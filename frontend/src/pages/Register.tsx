import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ApiError } from '../api'
import { api } from '../api'
import { Logo } from '../components/Layout'
import { Button, Card, Field, Input } from '../components/ui'

type RoleChoice = 'student' | 'employer'

/** Client-side checks mirror the server rules so users get feedback before submitting. */
export function validateRegistration(v: { fullName: string; email: string; password: string; confirm: string; role: RoleChoice; company: string }) {
  const errors: Record<string, string> = {}
  if (!v.fullName.trim()) errors.full_name = 'Full name is required'
  if (v.role === 'employer' && !v.company.trim()) errors.company_name = 'Company name is required'
  if (!/^\S+@\S+\.\S+$/.test(v.email.trim())) errors.email = 'Enter a valid email address'
  if (v.password.length < 8) errors.password = 'Password must be at least 8 characters'
  if (v.confirm !== v.password) errors.confirm_password = 'Passwords do not match'
  return errors
}

export default function Register() {
  const navigate = useNavigate()
  const [role, setRole] = useState<RoleChoice>('student')
  const [fullName, setFullName] = useState('')
  const [company, setCompany] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function submit(e: FormEvent) {
    e.preventDefault()
    setFormError(null)
    const found = validateRegistration({ fullName, email, password, confirm, role, company })
    setErrors(found)
    if (Object.keys(found).length) return

    setBusy(true)
    try {
      await api.register({
        role,
        full_name: fullName,
        email,
        password,
        confirm_password: confirm,
        company_name: role === 'employer' ? company : undefined,
      })
      navigate('/login', { state: { notice: 'Account created. You can log in now.' } })
    } catch (err) {
      if (err instanceof ApiError) {
        if (Object.keys(err.fieldErrors).length) setErrors(err.fieldErrors)
        else if (err.status === 409) setErrors({ email: err.message })
        else setFormError(err.message)
      } else setFormError('Something went wrong. Try again.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="grid min-h-screen place-items-center px-4 py-8">
      <div className="w-full max-w-md">
        <div className="mb-6 flex justify-center">
          <Logo />
        </div>
        <Card>
          <h1 className="text-xl font-bold">Create your account</h1>
          <div role="radiogroup" aria-label="I am a" className="mt-4 grid grid-cols-2 gap-1 rounded-lg bg-canvas p-1">
            {(['student', 'employer'] as const).map((r) => (
              <button
                key={r}
                type="button"
                role="radio"
                aria-checked={role === r}
                onClick={() => setRole(r)}
                className={`rounded-md px-3 py-2 text-sm font-semibold capitalize ${role === r ? 'bg-white shadow-sm' : 'text-muted'}`}
              >
                {r}
              </button>
            ))}
          </div>
          {formError && <p role="alert" className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-800">{formError}</p>}
          <form onSubmit={submit} noValidate className="mt-4 space-y-4">
            {role === 'employer' && (
              <Field label="Company name" error={errors.company_name}>
                <Input value={company} onChange={(e) => setCompany(e.target.value)} />
              </Field>
            )}
            <Field label={role === 'employer' ? 'Contact person' : 'Full name'} error={errors.full_name}>
              <Input autoComplete="name" value={fullName} onChange={(e) => setFullName(e.target.value)} />
            </Field>
            <Field label={role === 'employer' ? 'Work email' : 'Email'} error={errors.email}>
              <Input type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} />
            </Field>
            <Field label="Password" error={errors.password} hint="At least 8 characters">
              <Input type="password" autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} />
            </Field>
            <Field label="Confirm password" error={errors.confirm_password ?? errors.request}>
              <Input type="password" autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} />
            </Field>
            <Button type="submit" disabled={busy} className="w-full">
              {busy ? 'Creating account…' : 'Create account'}
            </Button>
          </form>
        </Card>
        <p className="mt-4 text-center text-sm text-muted">
          Already have an account?{' '}
          <Link to="/login" className="font-semibold text-brand-700 hover:underline">
            Log in
          </Link>
        </p>
      </div>
    </div>
  )
}
