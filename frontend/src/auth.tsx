import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from 'react'
import { api, loadSession, saveSession, type Role, type Session } from './api'

interface AuthValue {
  session: Session | null
  login: (email: string, password: string) => Promise<Role>
  logout: () => void
}

const AuthContext = createContext<AuthValue | null>(null)

export const HOME: Record<Role, string> = {
  student: '/student',
  employer: '/employer',
  admin: '/admin/listings',
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(() => loadSession())

  const login = useCallback(async (email: string, password: string) => {
    const res = await api.login(email, password)
    const next: Session = { token: res.access_token, role: res.role, fullName: res.full_name }
    saveSession(next)
    setSession(next)
    return res.role
  }, [])

  const logout = useCallback(() => {
    saveSession(null)
    setSession(null)
  }, [])

  const value = useMemo(() => ({ session, login, logout }), [session, login, logout])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthValue {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
