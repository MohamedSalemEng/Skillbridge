import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, type Notifications } from '../api'
import { formatDateTime } from './ui'

const POLL_MS = 60_000

/** FR-46: in-app notifications, refreshed every minute and when the menu opens. */
export function NotificationBell() {
  const navigate = useNavigate()
  const [data, setData] = useState<Notifications | null>(null)
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)

  const load = () => api.notifications().then(setData).catch(() => undefined)
  useEffect(() => {
    load()
    const t = setInterval(load, POLL_MS)
    return () => clearInterval(t)
  }, [])
  useEffect(() => {
    if (!open) return
    const close = (e: MouseEvent) => box.current && !box.current.contains(e.target as Node) && setOpen(false)
    const esc = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false)
    document.addEventListener('mousedown', close)
    document.addEventListener('keydown', esc)
    return () => {
      document.removeEventListener('mousedown', close)
      document.removeEventListener('keydown', esc)
    }
  }, [open])

  const unread = data?.unread ?? 0

  async function openItem(n: Notifications['items'][number]) {
    setOpen(false)
    if (!n.read) {
      await api.readNotification(n.id).catch(() => undefined)
      load()
    }
    if (n.link) {
      const [path, hash] = n.link.split('#')
      navigate(path + (hash ? `#${hash}` : ''))
    }
  }

  return (
    <div ref={box} className="relative">
      <button
        type="button"
        aria-label={unread ? `Notifications, ${unread} unread` : 'Notifications'}
        aria-expanded={open}
        onClick={() => { setOpen((o) => !o); if (!open) load() }}
        className="relative grid size-9 place-items-center rounded-lg border border-line hover:bg-canvas"
      >
        <svg aria-hidden viewBox="0 0 24 24" className="size-[18px]" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M6 8a6 6 0 1 1 12 0c0 7 3 9 3 9H3s3-2 3-9" />
          <path d="M10.3 21a1.94 1.94 0 0 0 3.4 0" />
        </svg>
        {unread > 0 && (
          <span className="absolute -right-1.5 -top-1.5 min-w-[1.15rem] rounded-full bg-red-600 px-1 text-center text-[11px] font-bold leading-[1.15rem] text-white">
            {unread > 9 ? '9+' : unread}
          </span>
        )}
      </button>
      {open && (
        <div className="absolute right-0 z-50 mt-2 w-[min(22rem,calc(100vw-2rem))] overflow-hidden rounded-xl border border-line bg-white shadow-lg">
          <div className="flex items-center justify-between border-b border-line px-4 py-2.5">
            <p className="text-sm font-semibold">Notifications</p>
            {unread > 0 && (
              <button type="button" className="text-xs font-semibold text-brand-700 hover:underline" onClick={() => api.readAllNotifications().then(load)}>
                Mark all as read
              </button>
            )}
          </div>
          {!data || data.items.length === 0 ? (
            <p className="px-4 py-6 text-center text-sm text-muted">You are all caught up.</p>
          ) : (
            <ul className="max-h-96 divide-y divide-line overflow-y-auto">
              {data.items.map((n) => (
                <li key={n.id}>
                  <button type="button" onClick={() => openItem(n)} className={`flex w-full gap-2.5 px-4 py-3 text-left hover:bg-canvas ${n.read ? '' : 'bg-brand-50/50'}`}>
                    <span aria-hidden className={`mt-1.5 size-2 shrink-0 rounded-full ${n.read ? 'bg-transparent' : 'bg-brand-600'}`} />
                    <span className="min-w-0">
                      <span className={`block text-sm ${n.read ? 'text-muted' : 'font-medium'}`}>{n.text}</span>
                      <span className="block text-xs text-muted">{formatDateTime(n.created_at)}</span>
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  )
}
