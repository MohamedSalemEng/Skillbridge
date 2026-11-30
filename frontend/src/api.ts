// Typed client for the SkillBridge REST API. Every request carries the JWT in the Authorization header.

export type Role = 'student' | 'employer' | 'admin'
export type OpportunityType = 'internship' | 'project'
export type ListingStatus = 'pending_approval' | 'approved' | 'removed' | 'closed'
export type ApplicationStatus = 'pending' | 'under_review' | 'shortlisted' | 'accepted' | 'rejected'

export interface Skill {
  id: number
  name: string
}
export interface MatchSkill {
  skill_id: number
  name: string
  weight: number
}
export interface Match {
  score: number
  matched: MatchSkill[]
  missing: MatchSkill[]
  matched_weight: number
  total_weight: number
  explanation: string
}
export interface RequiredSkill {
  skill_id: number
  name: string
  weight: number
  matched: boolean | null
}
export interface OpportunityCard {
  id: number
  title: string
  company_name: string
  type: OpportunityType
  location: string
  deadline: string
  positions: number
  deadline_passed: boolean
  skills: RequiredSkill[]
  match: Match
}
export interface OpportunityDetail extends OpportunityCard {
  description: string
  duration: string
  status: ListingStatus
  has_applied: boolean
  can_apply: boolean
  cannot_apply_reason: string | null
}
export interface OpportunityPage {
  items: OpportunityCard[]
  page: number
  page_size: number
  total: number
  total_pages: number
}
export interface StudentProfile {
  full_name: string
  email: string
  university: string | null
  major: string | null
  graduation_year: number | null
  career_goals: string | null
  interests: string | null
  skills: Skill[]
  completeness: number
  completeness_missing: string[]
}
export interface StudentDashboard {
  completeness: number
  completeness_missing: string[]
  has_skills: boolean
  recommended: OpportunityCard[]
  application_counts: Record<ApplicationStatus, number>
  in_demand_skills: { name: string; listings: number; have: boolean }[]
}
export interface Application {
  id: number
  opportunity_id: number
  title: string
  company_name: string
  status: ApplicationStatus
  created_at: string
}
export interface Applicant {
  application_id: number
  student_id: number
  full_name: string
  university: string | null
  major: string | null
  interests: string | null
  skills: string[]
  match: Match
  status: ApplicationStatus
  created_at: string
}
export interface MyListing {
  id: number
  title: string
  type: OpportunityType
  deadline: string
  status: ListingStatus
  removal_reason: string | null
  applicant_count: number
}
export interface FullListing {
  id: number
  title: string
  company_name: string
  type: OpportunityType
  location: string
  duration: string
  deadline: string
  positions: number
  description: string
  status: ListingStatus
  removal_reason: string | null
  created_at: string
  reviewed_at: string | null
  skills: RequiredSkill[]
}
export interface EmployerProfile {
  company_name: string
  industry: string | null
  size: string | null
  website: string | null
  location: string | null
  description: string | null
}
export interface EmployerDashboard {
  active_listings: number
  total_applicants: number
  applicants_by_status: Record<ApplicationStatus, number>
  listings: { id: number; title: string; status: ListingStatus; applicants: number }[]
}

// ---------- session storage ----------
const STORAGE_KEY = 'skillbridge_auth'
export interface Session {
  token: string
  role: Role
  fullName: string
}
export function loadSession(): Session | null {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    return raw ? (JSON.parse(raw) as Session) : null
  } catch {
    return null
  }
}
export function saveSession(s: Session | null): void {
  try {
    if (s) localStorage.setItem(STORAGE_KEY, JSON.stringify(s))
    else localStorage.removeItem(STORAGE_KEY)
  } catch {
    /* storage unavailable: the session then only lasts until the page is reloaded */
  }
}

// ---------- errors ----------
export class ApiError extends Error {
  status: number
  fieldErrors: Record<string, string>
  constructor(status: number, message: string, fieldErrors: Record<string, string> = {}) {
    super(message)
    this.status = status
    this.fieldErrors = fieldErrors
  }
}

type Params = Record<string, string | number | undefined | null>

async function request<T>(
  path: string,
  opts: { method?: string; body?: unknown; params?: Params; auth?: boolean } = {},
): Promise<T> {
  const { method = 'GET', body, params, auth = true } = opts
  const url = new URL('/api' + path, window.location.origin)
  for (const [k, v] of Object.entries(params ?? {})) {
    if (v !== undefined && v !== null && v !== '') url.searchParams.set(k, String(v))
  }
  const headers: Record<string, string> = {}
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  const session = loadSession()
  if (auth && session) headers['Authorization'] = `Bearer ${session.token}`

  let res: Response
  try {
    res = await fetch(url, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) })
  } catch {
    throw new ApiError(0, 'Cannot reach the server. Check your connection and try again.')
  }

  if (res.ok) return (res.status === 204 ? undefined : await res.json()) as T

  let message = `Request failed (${res.status})`
  let fieldErrors: Record<string, string> = {}
  try {
    const data = await res.json()
    if (typeof data.detail === 'string') message = data.detail
    if (data.errors) fieldErrors = data.errors
  } catch {
    /* no JSON body */
  }
  if (res.status === 401 && auth && session) {
    // The token expired or is no longer valid: leave the protected area.
    saveSession(null)
    window.location.assign('/login')
  }
  throw new ApiError(res.status, message, fieldErrors)
}

export const api = {
  login: (email: string, password: string) =>
    request<{ access_token: string; role: Role; full_name: string }>('/auth/login', {
      method: 'POST',
      body: { email, password },
      auth: false,
    }),
  register: (body: Record<string, unknown>) =>
    request<{ id: number }>('/auth/register', { method: 'POST', body, auth: false }),

  skills: (q = '') => request<Skill[]>('/skills', { params: { q } }),

  studentProfile: () => request<StudentProfile>('/students/me'),
  saveStudentProfile: (body: Record<string, unknown>) =>
    request<StudentProfile>('/students/me', { method: 'PUT', body }),
  addSkill: (skill_id: number) => request<Skill[]>('/students/me/skills', { method: 'POST', body: { skill_id } }),
  removeSkill: (id: number) => request<Skill[]>(`/students/me/skills/${id}`, { method: 'DELETE' }),
  studentDashboard: () => request<StudentDashboard>('/students/me/dashboard'),

  browse: (params: Params) => request<OpportunityPage>('/opportunities', { params }),
  opportunity: (id: number) => request<OpportunityDetail>(`/opportunities/${id}`),
  apply: (opportunity_id: number) =>
    request<Application>('/applications', { method: 'POST', body: { opportunity_id } }),
  myApplications: (status?: string) => request<Application[]>('/applications/me', { params: { status } }),

  employerProfile: () => request<EmployerProfile>('/employers/me'),
  saveEmployerProfile: (body: Record<string, unknown>) =>
    request<EmployerProfile>('/employers/me', { method: 'PUT', body }),
  employerDashboard: () => request<EmployerDashboard>('/employers/me/dashboard'),
  myListings: () => request<MyListing[]>('/opportunities/mine'),
  myListing: (id: number) => request<FullListing>(`/opportunities/mine/${id}`),
  createListing: (body: Record<string, unknown>) =>
    request<MyListing>('/opportunities', { method: 'POST', body }),
  editListing: (id: number, body: Record<string, unknown>) =>
    request<MyListing>(`/opportunities/${id}`, { method: 'PUT', body }),
  closeListing: (id: number) => request<MyListing>(`/opportunities/${id}/close`, { method: 'POST' }),
  applicants: (id: number) => request<Applicant[]>(`/opportunities/${id}/applications`),
  setStatus: (applicationId: number, status: ApplicationStatus) =>
    request<Application>(`/applications/${applicationId}/status`, { method: 'PATCH', body: { status } }),

  adminListings: (status: string) => request<FullListing[]>('/admin/listings', { params: { status } }),
  adminDecide: (id: number, action: 'approve' | 'remove', reason?: string) =>
    request<FullListing>(`/admin/listings/${id}`, { method: 'PATCH', body: { action, reason } }),
}
