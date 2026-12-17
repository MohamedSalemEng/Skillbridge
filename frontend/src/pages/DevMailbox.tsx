import { Fragment, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { Logo } from '../components/Layout'
import { Button, Spinner, formatDateTime, useLoad } from '../components/ui'

/** Development only: the emails SkillBridge would have sent. Links open in this browser. */
export default function DevMailbox() {
  const { data, error, loading, reload } = useLoad(() => api.devMailbox())
  const [open, setOpen] = useState<number | null>(null)
  const shown = open ?? data?.[0]?.id ?? null

  return (
    <div className="mx-auto max-w-4xl px-4 py-8">
      <div className="flex items-center justify-between gap-3">
        <Logo />
        <Link to="/login" className="text-sm font-semibold text-brand-700 hover:underline">Log in</Link>
      </div>
      <div className="mt-6 rounded-lg border border-dashed border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-900">
        <strong>Development mailbox.</strong> No email server is set up, so the emails SkillBridge sends are kept here
        instead. It switches off when SMTP_HOST is set or DEV_MAILBOX is false.
      </div>
      <div className="mt-4 flex items-center justify-between">
        <h1 className="text-xl font-bold">Sent emails</h1>
        <Button variant="secondary" onClick={reload}>Refresh</Button>
      </div>
      {loading && !data ? <Spinner /> : error || !data ? (
        <p className="mt-4 text-sm text-muted">The development mailbox is turned off.</p>
      ) : data.length === 0 ? (
        <p className="mt-4 text-sm text-muted">No emails yet. Register an account or use Forgot password.</p>
      ) : (
        <div className="mt-4 grid gap-4 md:grid-cols-[18rem_1fr]">
          <ul className="divide-y divide-line overflow-hidden rounded-xl border border-line bg-white">
            {data.map((m) => (
              <li key={m.id}>
                <button type="button" onClick={() => setOpen(m.id)} aria-current={shown === m.id}
                  className={`w-full px-3 py-2.5 text-left hover:bg-canvas ${shown === m.id ? 'bg-brand-50' : ''}`}>
                  <span className="block truncate text-sm font-medium">{m.subject}</span>
                  <span className="block truncate text-xs text-muted">{m.to_address} · {formatDateTime(m.created_at)}</span>
                </button>
              </li>
            ))}
          </ul>
          {data.filter((m) => m.id === shown).map((m) => (
            <article key={m.id} className="rounded-xl border border-line bg-white p-5">
              <h2 className="font-semibold">{m.subject}</h2>
              <p className="text-xs text-muted">To {m.to_address} · {formatDateTime(m.created_at)}</p>
              <div className="mt-4 whitespace-pre-wrap break-words text-sm">{linkify(m.body)}</div>
            </article>
          ))}
        </div>
      )}
    </div>
  )
}

/** Turns links to this site into in-app links, so the token flows stay in the same tab. */
function linkify(text: string) {
  return text.split(/(https?:\/\/\S+)/g).map((part, i) => {
    if (!/^https?:\/\//.test(part)) return <Fragment key={i}>{part}</Fragment>
    const url = new URL(part)
    const local = url.host === window.location.host || url.hostname === 'localhost'
    return local
      ? <Link key={i} to={url.pathname + url.search} className="font-medium text-brand-700 underline">{part}</Link>
      : <a key={i} href={part} className="font-medium text-brand-700 underline">{part}</a>
  })
}
