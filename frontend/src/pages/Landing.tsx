import { Link } from 'react-router-dom'
import { Logo } from '../components/Layout'
import { ButtonLink } from '../components/ui'
import { HOME, useAuth } from '../auth'

const STEPS = [
  { title: 'Build your profile', text: 'List the skills you have. One shared skill list keeps students and employers speaking the same language.' },
  { title: 'See how well you match', text: 'Every opportunity shows a transparent score and the exact skills you are missing, weighted by how much they matter.' },
  { title: 'Apply and follow up', text: 'Apply in one click and watch your application move from Pending to a decision made by a real person.' },
]

export default function Landing() {
  const { session } = useAuth()
  return (
    <div className="min-h-screen">
      <header className="mx-auto flex max-w-6xl items-center justify-between px-4 py-4">
        <Logo />
        <div className="flex items-center gap-2">
          {session ? (
            <ButtonLink to={HOME[session.role]}>Open my portal</ButtonLink>
          ) : (
            <>
              <ButtonLink to="/login" variant="ghost">Log in</ButtonLink>
              <ButtonLink to="/register">Register</ButtonLink>
            </>
          )}
        </div>
      </header>

      <section className="mx-auto max-w-4xl px-4 pb-16 pt-16 text-center sm:pt-24">
        <p className="mb-4 inline-block rounded-full bg-brand-50 px-3 py-1 text-xs font-semibold uppercase tracking-wide text-brand-700">
          Internships and projects, matched by skill
        </p>
        <h1 className="text-4xl font-bold tracking-tight sm:text-6xl">Find the opportunity that fits the skills you already have.</h1>
        <p className="mx-auto mt-5 max-w-2xl text-lg text-muted">
          SkillBridge compares your skills with what each internship or project asks for, and tells you what is missing, so you know where to apply and what to learn next.
        </p>
        <div className="mt-8 flex flex-wrap justify-center gap-3">
          <ButtonLink to="/register" className="px-5 py-3 text-base">Get started</ButtonLink>
          <ButtonLink to={session ? '/student/opportunities' : '/login'} variant="secondary" className="px-5 py-3 text-base">
            Browse opportunities
          </ButtonLink>
        </div>
      </section>

      <section className="mx-auto grid max-w-6xl gap-4 px-4 pb-20 md:grid-cols-3">
        {STEPS.map((s, i) => (
          <div key={s.title} className="rounded-xl border border-line bg-white p-6">
            <span className="grid size-8 place-items-center rounded-full bg-brand-600 text-sm font-bold text-white">{i + 1}</span>
            <h2 className="mt-4 text-lg font-semibold">{s.title}</h2>
            <p className="mt-2 text-sm text-muted">{s.text}</p>
          </div>
        ))}
      </section>

      <footer className="border-t border-line bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2 px-4 py-5 text-sm text-muted">
          <span>© SkillBridge, Software Engineering course project</span>
          <nav className="flex gap-4" aria-label="Footer">
            <Link to="/">About</Link>
            <Link to="/">Contact</Link>
            <Link to="/">Terms</Link>
          </nav>
        </div>
      </footer>
    </div>
  )
}
