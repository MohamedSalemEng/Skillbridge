import { useEffect, useState, type ButtonHTMLAttributes, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from 'react'
import { Link } from 'react-router-dom'
import { ApiError, type ApplicationStatus, type ListingStatus } from '../api'

// ---------- buttons ----------
type Variant = 'primary' | 'secondary' | 'danger' | 'ghost'
const VARIANTS: Record<Variant, string> = {
  primary: 'bg-brand-600 text-white hover:bg-brand-700 disabled:bg-brand-600/50',
  secondary: 'bg-white text-ink border border-line hover:bg-canvas disabled:text-muted',
  danger: 'bg-red-600 text-white hover:bg-red-700 disabled:bg-red-600/50',
  ghost: 'text-brand-700 hover:bg-brand-50 disabled:text-muted',
}
const BASE = 'inline-flex items-center justify-center gap-2 rounded-lg px-3.5 py-2 text-sm font-semibold transition-colors disabled:cursor-not-allowed'

export function Button({ variant = 'primary', className = '', ...props }: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant }) {
  return <button {...props} className={`${BASE} ${VARIANTS[variant]} ${className}`} />
}
export function ButtonLink({ to, variant = 'primary', children, className = '' }: { to: string; variant?: Variant; children: ReactNode; className?: string }) {
  return (
    <Link to={to} className={`${BASE} ${VARIANTS[variant]} ${className}`}>
      {children}
    </Link>
  )
}

// ---------- layout pieces ----------
export function Card({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <section className={`rounded-xl border border-line bg-white p-5 shadow-[0_1px_2px_rgba(16,24,40,0.04)] ${className}`}>{children}</section>
}
export function PageHeader({ title, subtitle, action }: { title: string; subtitle?: string; action?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-muted">{subtitle}</p>}
      </div>
      {action}
    </div>
  )
}

// ---------- form fields ----------
export function Field({ label, error, hint, children }: { label: string; error?: string; hint?: string; children: ReactNode }) {
  return (
    <label className="block">
      <span className="mb-1 block text-sm font-medium">{label}</span>
      {children}
      {hint && !error && <span className="mt-1 block text-xs text-muted">{hint}</span>}
      {error && (
        <span role="alert" className="mt-1 block text-xs font-medium text-red-700">
          {error}
        </span>
      )}
    </label>
  )
}
const CONTROL = 'w-full rounded-lg border border-line bg-white px-3 py-2 text-sm placeholder:text-muted/70 focus:border-brand-500 disabled:bg-canvas'
export const Input = (props: InputHTMLAttributes<HTMLInputElement>) => <input {...props} className={`${CONTROL} ${props.className ?? ''}`} />
export const Select = (props: SelectHTMLAttributes<HTMLSelectElement>) => <select {...props} className={`${CONTROL} ${props.className ?? ''}`} />
export const Textarea = (props: TextareaHTMLAttributes<HTMLTextAreaElement>) => <textarea {...props} className={`${CONTROL} ${props.className ?? ''}`} />

// ---------- feedback states ----------
export function Spinner({ label = 'Loading' }: { label?: string }) {
  return (
    <div role="status" className="flex items-center justify-center gap-3 py-16 text-sm text-muted">
      <span className="size-5 animate-spin rounded-full border-2 border-line border-t-brand-600" />
      {label}…
    </div>
  )
}
export function EmptyState({ title, text, action }: { title: string; text?: string; action?: ReactNode }) {
  return (
    <div className="rounded-xl border border-dashed border-line bg-white px-6 py-12 text-center">
      <p className="font-semibold">{title}</p>
      {text && <p className="mx-auto mt-1 max-w-sm text-sm text-muted">{text}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}
export function ErrorBox({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const message = error instanceof ApiError ? error.message : 'Something went wrong.'
  return (
    <div role="alert" className="flex items-center justify-between gap-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
      <span>{message}</span>
      {onRetry && (
        <Button variant="secondary" onClick={onRetry}>
          Retry
        </Button>
      )}
    </div>
  )
}

/** Loads data once (and again on retry or when the dependencies change), with loading and error states. */
export function useLoad<T>(load: () => Promise<T>, deps: unknown[] = []) {
  const [state, setState] = useState<{ data?: T; error?: unknown; loading: boolean }>({ loading: true })
  const [tick, setTick] = useState(0)
  useEffect(() => {
    let cancelled = false
    setState((s) => ({ ...s, loading: true, error: undefined }))
    load().then(
      (data) => !cancelled && setState({ data, loading: false }),
      (error) => !cancelled && setState({ error, loading: false }),
    )
    return () => {
      cancelled = true
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick])
  return { ...state, reload: () => setTick((t) => t + 1), setData: (data: T) => setState({ data, loading: false }) }
}

// ---------- badges ----------
export function matchTone(score: number): 'high' | 'mid' | 'low' {
  if (score >= 70) return 'high'
  if (score >= 40) return 'mid'
  return 'low'
}
const TONE_CLASS = {
  high: 'bg-emerald-50 text-emerald-800 ring-emerald-200',
  mid: 'bg-amber-50 text-amber-800 ring-amber-200',
  low: 'bg-slate-100 text-slate-700 ring-slate-200',
}
export function MatchBadge({ score, size = 'sm' }: { score: number; size?: 'sm' | 'lg' }) {
  const tone = matchTone(score)
  return (
    <span
      aria-label={`Match score ${score} percent`}
      data-tone={tone}
      className={`inline-flex shrink-0 flex-col items-center justify-center rounded-lg ring-1 ${TONE_CLASS[tone]} ${size === 'lg' ? 'px-5 py-3' : 'px-3 py-1.5'}`}
    >
      <span className={`${size === 'lg' ? 'text-3xl' : 'text-lg'} font-bold leading-none tabular-nums`}>{score}%</span>
      <span className="mt-0.5 text-[10px] font-semibold uppercase tracking-wide">match</span>
    </span>
  )
}

const LEVEL_SHORT: Record<number, string> = { 1: 'Beginner', 2: 'Intermediate', 3: 'Advanced', 4: 'Expert' }

/** A skill as a chip. With minLevel > 1 the required level is shown; "partial" means the student has it below that level. */
export function SkillChip({ name, weight, tone = 'neutral', minLevel, yourLevel }: {
  name: string; weight?: number; tone?: 'have' | 'missing' | 'neutral' | 'partial'; minLevel?: number; yourLevel?: number | null
}) {
  const cls = {
    have: 'bg-emerald-50 text-emerald-800 ring-emerald-200',
    missing: 'bg-red-50 text-red-800 ring-red-200',
    partial: 'bg-amber-50 text-amber-900 ring-amber-200',
    neutral: 'bg-slate-100 text-slate-700 ring-slate-200',
  }[tone]
  const prefix = tone === 'have' ? '✓ ' : tone === 'missing' ? '✕ ' : tone === 'partial' ? '◐ ' : ''
  const title =
    tone === 'partial' && minLevel && yourLevel
      ? `You are ${LEVEL_SHORT[yourLevel]}; this needs ${LEVEL_SHORT[minLevel]}`
      : minLevel && minLevel > 1 ? `Needs ${LEVEL_SHORT[minLevel]} or higher` : undefined
  return (
    <span title={title} className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ${cls}`}>
      {prefix}
      {name}
      {minLevel !== undefined && minLevel > 1 && <span className="text-[10px] opacity-80">({LEVEL_SHORT[minLevel]}+)</span>}
      {weight !== undefined && <span className="text-[10px] opacity-70">·{weight}</span>}
    </span>
  )
}

export function skillTone(s: { matched: boolean | null; partial?: boolean }): 'have' | 'missing' | 'partial' {
  return s.matched ? 'have' : s.partial ? 'partial' : 'missing'
}

export const APPLICATION_LABEL: Record<ApplicationStatus, string> = {
  pending: 'Pending',
  under_review: 'Under review',
  shortlisted: 'Shortlisted',
  accepted: 'Accepted',
  rejected: 'Rejected',
}
const APP_TONE: Record<ApplicationStatus, string> = {
  pending: 'bg-slate-100 text-slate-700 ring-slate-200',
  under_review: 'bg-blue-50 text-blue-800 ring-blue-200',
  shortlisted: 'bg-violet-50 text-violet-800 ring-violet-200',
  accepted: 'bg-emerald-50 text-emerald-800 ring-emerald-200',
  rejected: 'bg-red-50 text-red-800 ring-red-200',
}
export function StatusBadge({ status }: { status: ApplicationStatus }) {
  return <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ${APP_TONE[status]}`}>{APPLICATION_LABEL[status]}</span>
}

export const LISTING_LABEL: Record<ListingStatus, string> = {
  pending_approval: 'Pending approval',
  approved: 'Approved',
  removed: 'Removed',
  closed: 'Closed',
}
const LISTING_TONE: Record<ListingStatus, string> = {
  pending_approval: 'bg-amber-50 text-amber-800 ring-amber-200',
  approved: 'bg-emerald-50 text-emerald-800 ring-emerald-200',
  removed: 'bg-red-50 text-red-800 ring-red-200',
  closed: 'bg-slate-100 text-slate-700 ring-slate-200',
}
export function ListingBadge({ status }: { status: ListingStatus }) {
  return <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ${LISTING_TONE[status]}`}>{LISTING_LABEL[status]}</span>
}

export function formatDate(iso: string): string {
  return new Date(iso.length === 10 ? iso + 'T00:00:00' : iso).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })
}
export const TYPE_LABEL = { internship: 'Internship', project: 'Project' } as const

// ---------- dialog ----------
/** Centered dialog. Escape and the backdrop close it. */
export function Modal({ title, onClose, children, wide = false }: { title: string; onClose: () => void; children: ReactNode; wide?: boolean }) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])
  return (
    <div className="fixed inset-0 z-50 grid place-items-center overflow-y-auto bg-black/40 px-4 py-8" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div role="dialog" aria-modal="true" aria-label={title} className={`w-full ${wide ? 'max-w-2xl' : 'max-w-lg'} rounded-xl bg-white p-6 shadow-xl`}>
        <div className="flex items-start justify-between gap-4">
          <h2 className="text-lg font-bold">{title}</h2>
          <button type="button" onClick={onClose} aria-label="Close" className="-m-1 rounded p-1 text-muted hover:bg-canvas hover:text-ink">✕</button>
        </div>
        <div className="mt-4">{children}</div>
      </div>
    </div>
  )
}

export function formatDateTime(iso: string): string {
  return new Date(iso).toLocaleString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' })
}
