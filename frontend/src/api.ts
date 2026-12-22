// Typed client for the SkillBridge REST API. Every request carries the JWT in the Authorization header.

export type Role = 'student' | 'employer' | 'admin'
export type OpportunityType = 'internship' | 'project'
export type ListingStatus = 'pending_approval' | 'approved' | 'removed' | 'closed'
export type ApplicationStatus = 'pending' | 'shortlisted' | 'accepted' | 'rejected'

export interface Skill {
  id: number
  name: string
}
export type Level = 1 | 2 | 3 | 4
export const LEVEL_NAME: Record<number, string> = { 1: 'Beginner', 2: 'Intermediate', 3: 'Advanced', 4: 'Expert' }
export interface MatchSkill {
  skill_id: number
  name: string
  weight: number
  min_level: number
  your_level: number | null
}
export interface Match {
  score: number
  matched: MatchSkill[]
  partial: MatchSkill[]
  missing: MatchSkill[]
  matched_weight: number
  total_weight: number
  explanation: string
}
export interface RequiredSkill {
  skill_id: number
  name: string
  weight: number
  min_level: number
  matched: boolean | null
  partial: boolean
  your_level: number | null
}
export interface StudentSkill {
  id: number
  name: string
  level: number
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
  employer_id: number
  company_rating: number | null
  company_review_count: number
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
  skills: StudentSkill[]
  completeness: number
  completeness_missing: string[]
  cv: UploadedCv | null
}
export interface UploadedCv { filename: string; size: number; uploaded_at: string }
export interface StudentDashboard {
  completeness: number
  completeness_missing: string[]
  has_skills: boolean
  recommended: OpportunityCard[]
  application_counts: Record<ApplicationStatus, number>
  in_demand_skills: { name: string; listings: number; have: boolean }[]
  my_skills: { name: string; level: number; listings: number }[]
  open_listing_count: number
}
export type ReviewState = 'not_applicable' | 'waiting' | 'open' | 'done'
export interface Application {
  id: number
  opportunity_id: number
  title: string
  company_name: string
  type: OpportunityType
  status: ApplicationStatus
  created_at: string
  review_state: ReviewState
  review_opens_on: string | null
  my_rating: number | null
}
export interface Review {
  id: number
  rating: number
  would_recommend: boolean
  comment: string
  reviewer: string
  opportunity_title: string
  created_at: string
}
export interface CompanyReviews {
  employer_id: number
  company_name: string
  average: number | null
  count: number
  recommend_percent: number | null
  reviews: Review[]
}
export interface Applicant {
  application_id: number
  student_id: number
  full_name: string
  university: string | null
  major: string | null
  graduation_year: number | null
  interests: string | null
  skills: string[]
  skill_levels: StudentSkill[]
  project_count: number
  experience_count: number
  certificate_count: number
  portfolio_slug: string | null
  has_cv: boolean
  feedback: { average: number; count: number; would_rehire: number } | null
  interview: InterviewBrief | null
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

type Params = Record<string, string | number | boolean | undefined | null | (string | number)[]>

// ---------- Part A: growth, roadmap, CV and portfolio ----------
export interface LevelPoint { level: number; changed_at: string }
export type GoalStatus = 'achieved' | 'in_progress' | 'overdue' | 'not_started'
export interface GoalStep { id: number; kind: string; title: string; detail: string; done: boolean; can_tick: boolean }
export type CheckinMood = 'on_track' | 'stuck' | 'behind'
export interface GoalCheckin { id: number; mood: CheckinMood; note: string | null; reply: string; created_at: string }
export interface Goal {
  id: number
  skill_id: number
  skill_name: string
  target_level: number
  target_date: string | null
  current_level: number | null
  status: GoalStatus
  achieved_at: string | null
  // the coach (filled on the Goals tab)
  steps: GoalStep[]
  done_steps: number
  total_steps: number
  next_step: string | null
  pace: 'on_track' | 'behind' | 'overdue' | null
  pace_text: string | null
  checkin_due: boolean
  next_checkin: string | null
  checkins: GoalCheckin[]
  open_listings: number
  listings: { id: number; title: string; company: string }[]
}
export interface CheckinResult { reply: string; suggested_date: string | null; goals: Goal[] }
export interface CalendarFeed { enabled: boolean; url: string | null; webcal_url: string | null; google_url: string | null; public: boolean }
export interface TrackedSkill { skill_id: number; name: string; level: number; history: LevelPoint[]; goal: Goal | null }
export type GapStatus = 'met' | 'below' | 'missing'
export interface TargetSkill {
  skill_id: number
  name: string
  needed_by: number
  listings: string[]
  required_level: number
  your_level: number | null
  status: GapStatus
}
export interface Career { id: number; name: string; description: string; skill_count: number }
export interface RoadmapStage {
  stage: number
  title: string
  skills: { skill_id: number; name: string; target_level: number; your_level: number | null; status: GapStatus }[]
  met: number
  total: number
  done: boolean
  projects: { title: string; description: string }[]
}
export interface Roadmap { career: Career | null; stages: RoadmapStage[]; progress: number; missing_skills: number; next_stage: number | null }
export interface PortfolioProject { id: number; title: string; description: string; link: string | null; skills_used: string | null; start_date: string | null; end_date: string | null }
export interface Certificate { id: number; name: string; issuer: string; issued_on: string | null; link: string | null }
export interface Experience { id: number; role: string; organization: string; start_date: string; end_date: string | null; description: string | null }
export interface Cv {
  full_name: string
  email: string | null
  university: string | null
  major: string | null
  graduation_year: number | null
  summary: string | null
  interests: string | null
  skills: { name: string; level: number; level_name: string }[]
  projects: PortfolioProject[]
  certificates: Certificate[]
  experience: Experience[]
  feedback: { company_name: string; opportunity_title: string; rating: number; would_rehire: boolean; strengths: string }[]
  portfolio_public: boolean
  portfolio_slug: string | null
  uploaded_cv: UploadedCv | null
}
export type CvSection = 'projects' | 'certificates' | 'experience'

// ---------- email verification, password reset, administration of users ----------
export interface DevMail { id: number; to_address: string; subject: string; body: string; created_at: string }
export interface AdminUser {
  id: number
  full_name: string
  email: string
  role: Role
  company_name: string | null
  is_active: boolean
  email_verified: boolean
  created_at: string
}
export interface AdminUsers { total: number; page: number; pages: number; items: AdminUser[] }
export interface PlatformStats {
  students: number
  employers: number
  pending_listings: number
  approved_listings: number
  new_users_30_days: number
  suspended_users: number
  unverified_users: number
  applications: number
  applications_by_status: Record<ApplicationStatus, number>
  accepted_placements: number
  upcoming_interviews: number
}

// ---------- Part C: calendar ----------
export type CalendarKind = 'interview' | 'interview_option' | 'deadline' | 'placement_start' | 'placement_end' | 'review_opens' | 'goal' | 'goal_checkin'
export interface CalendarEvent {
  id: string
  kind: CalendarKind
  title: string
  detail: string | null
  all_day: boolean
  day: string
  starts_at: string | null
  ends_at: string | null
  tentative: boolean
  done: boolean
  location: string | null
  link: string | null
}

// ---------- Part B: hiring tools ----------
export type InterviewStatus = 'proposed' | 'confirmed' | 'reschedule_requested' | 'cancelled' | 'completed'
export type InterviewMode = 'online' | 'in_person' | 'phone'
export interface InterviewBrief {
  id: number
  status: InterviewStatus
  scheduled_at: string | null
}
export interface Interview {
  id: number
  application_id: number
  opportunity_id: number
  opportunity_title: string
  company_name: string
  student_name: string
  mode: InterviewMode
  location: string
  duration_minutes: number
  note: string | null
  status: InterviewStatus
  scheduled_at: string | null
  slots: { id: number; starts_at: string }[]
  events: { actor: 'employer' | 'student'; action: string; detail: string | null; created_at: string }[]
  created_at: string
}
export interface InterviewInput {
  mode: InterviewMode
  location: string
  duration_minutes: number
  note: string | null
  slots: string[]
}
export interface ApplicantFilters {
  skill?: string[]
  min_score?: number | null
  university?: string
  grad_from?: number | null
  grad_to?: number | null
  min_projects?: number | null
  has_experience?: boolean | null
  status?: ApplicationStatus | ''
  sort?: 'score' | 'recent' | 'name' | 'graduation'
}
export interface CompareCandidate {
  application_id: number
  full_name: string
  university: string | null
  major: string | null
  graduation_year: number | null
  status: ApplicationStatus
  match: Match
  levels: Record<string, number | null>
  other_skills: string[]
  projects: { title: string; detail: string | null }[]
  experience: { title: string; detail: string | null }[]
  certificates: { title: string; detail: string | null }[]
  feedback: { company_name: string; rating: number; would_rehire: boolean; strengths: string }[]
  interview: InterviewBrief | null
}
export interface Comparison {
  required: { skill_id: number; name: string; weight: number; min_level: number }[]
  candidates: CompareCandidate[]
}
export interface Feedback {
  id: number
  application_id: number
  opportunity_title: string
  company_name: string
  student_name: string
  rating: number
  technical: number
  communication: number
  teamwork: number
  reliability: number
  strengths: string
  improvements: string | null
  would_rehire: boolean
  visible: boolean
  created_at: string
}
export interface FeedbackInput {
  application_id: number
  rating: number
  technical: number
  communication: number
  teamwork: number
  reliability: number
  strengths: string
  improvements: string | null
  would_rehire: boolean
}
export interface Placement {
  application_id: number
  student_name: string
  opportunity_title: string
  type: OpportunityType
  accepted_at: string | null
  ends_on: string | null
  state: 'waiting' | 'open' | 'done'
  feedback: Feedback | null
}
export interface Notifications {
  unread: number
  items: { id: number; text: string; link: string | null; created_at: string; read: boolean }[]
}

async function request<T>(
  path: string,
  opts: { method?: string; body?: unknown; params?: Params; auth?: boolean; raw?: boolean } = {},
): Promise<T> {
  const { method = 'GET', body, params, auth = true, raw = false } = opts
  const url = new URL('/api' + path, window.location.origin)
  for (const [k, v] of Object.entries(params ?? {})) {
    if (Array.isArray(v)) v.forEach((x) => url.searchParams.append(k, String(x)))
    else if (v !== undefined && v !== null && v !== '') url.searchParams.set(k, String(v))
  }
  const headers: Record<string, string> = {}
  const isForm = body instanceof FormData
  if (body !== undefined && !isForm) headers['Content-Type'] = 'application/json'
  const session = loadSession()
  if (auth && session) headers['Authorization'] = `Bearer ${session.token}`

  let res: Response
  try {
    res = await fetch(url, { method, headers, body: body === undefined ? undefined : isForm ? body : JSON.stringify(body) })
  } catch {
    throw new ApiError(0, 'Cannot reach the server. Check your connection and try again.')
  }

  if (res.ok) return (res.status === 204 ? undefined : raw ? await res.blob() : await res.json()) as T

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

  verifyEmail: (token: string) => request<{ message: string }>('/auth/verify-email', { method: 'POST', body: { token }, auth: false }),
  resendVerification: (email: string) => request<{ message: string }>('/auth/resend-verification', { method: 'POST', body: { email }, auth: false }),
  forgotPassword: (email: string) => request<{ message: string }>('/auth/forgot-password', { method: 'POST', body: { email }, auth: false }),
  resetPassword: (token: string, password: string, confirm_password: string) =>
    request<{ message: string }>('/auth/reset-password', { method: 'POST', body: { token, password, confirm_password }, auth: false }),
  authOptions: () => request<{ dev_mailbox: boolean; mail_viewer_url: string | null }>('/auth/options', { auth: false }),
  devMailbox: () => request<DevMail[]>('/dev/mailbox', { auth: false }),

  adminUsers: (params: { q?: string; role?: string; status?: string; page?: number }) => request<AdminUsers>('/admin/users', { params }),
  suspendUser: (id: number) => request<AdminUser>(`/admin/users/${id}/suspend`, { method: 'POST' }),
  reactivateUser: (id: number) => request<AdminUser>(`/admin/users/${id}/reactivate`, { method: 'POST' }),
  deleteUser: (id: number) => request<void>(`/admin/users/${id}`, { method: 'DELETE' }),
  adminStats: () => request<PlatformStats>('/admin/stats'),

  studentProfile: () => request<StudentProfile>('/students/me'),
  uploadCv: (file: File) => { const f = new FormData(); f.append('file', file); return request<UploadedCv>('/students/me/cv', { method: 'PUT', body: f }) },
  myCvFile: () => request<Blob>('/students/me/cv', { raw: true }),
  removeCv: () => request<void>('/students/me/cv', { method: 'DELETE' }),
  applicantCv: (applicationId: number) => request<Blob>(`/applications/${applicationId}/cv`, { raw: true }),
  saveStudentProfile: (body: Record<string, unknown>) =>
    request<StudentProfile>('/students/me', { method: 'PUT', body }),
  addSkill: (skill_id: number, level = 2) =>
    request<StudentSkill[]>('/students/me/skills', { method: 'POST', body: { skill_id, level } }),
  removeSkill: (id: number) => request<StudentSkill[]>(`/students/me/skills/${id}`, { method: 'DELETE' }),
  studentDashboard: () => request<StudentDashboard>('/students/me/dashboard'),

  browse: (params: Params) => request<OpportunityPage>('/opportunities', { params }),
  opportunity: (id: number) => request<OpportunityDetail>(`/opportunities/${id}`),
  apply: (opportunity_id: number) =>
    request<Application>('/applications', { method: 'POST', body: { opportunity_id } }),
  myApplications: (status?: string) => request<Application[]>('/applications/me', { params: { status } }),
  trackedSkills: () => request<TrackedSkill[]>('/growth/skills'),
  setLevel: (skillId: number, level: number) =>
    request<TrackedSkill[]>(`/growth/skills/${skillId}`, { method: 'PATCH', body: { level } }),
  goals: () => request<Goal[]>('/growth/goals'),
  setGoal: (body: { skill_id: number; target_level: number; target_date: string | null }) =>
    request<Goal[]>('/growth/goals', { method: 'PUT', body }),
  deleteGoal: (id: number) => request<Goal[]>(`/growth/goals/${id}`, { method: 'DELETE' }),
  tickGoalStep: (goalId: number, stepId: number, done: boolean) =>
    request<Goal[]>(`/growth/goals/${goalId}/steps/${stepId}`, { method: 'PATCH', body: { done } }),
  checkIn: (goalId: number, mood: CheckinMood, note: string) =>
    request<CheckinResult>(`/growth/goals/${goalId}/checkins`, { method: 'POST', body: { mood, note: note.trim() || null } }),
  targetSkills: () => request<{ listing_count: number; has_skills: boolean; skills: TargetSkill[] }>('/growth/target-skills'),
  careers: () => request<Career[]>('/growth/careers'),
  chooseCareer: (career_id: number | null) => request<Roadmap>('/growth/career', { method: 'PUT', body: { career_id } }),
  roadmap: () => request<Roadmap>('/growth/roadmap'),
  reachedRoadmapSkill: (skillId: number) =>
    request<Roadmap>(`/growth/roadmap/skills/${skillId}/reached`, { method: 'POST' }),
  myCv: () => request<Cv>('/portfolio/me'),
  addCvItem: (section: CvSection, body: Record<string, unknown>) =>
    request<unknown>(`/portfolio/${section}`, { method: 'POST', body }),
  editCvItem: (section: CvSection, id: number, body: Record<string, unknown>) =>
    request<unknown>(`/portfolio/${section}/${id}`, { method: 'PUT', body }),
  deleteCvItem: (section: CvSection, id: number) => request<void>(`/portfolio/${section}/${id}`, { method: 'DELETE' }),
  setPortfolioPublic: (pub: boolean) => request<Cv>('/portfolio/visibility', { method: 'PUT', body: { public: pub } }),
  publicPortfolio: (slug: string) => request<Cv>(`/portfolio/public/${slug}`, { auth: false }),
  writeReview: (body: { application_id: number; rating: number; would_recommend: boolean; comment: string }) =>
    request<Review>('/reviews', { method: 'POST', body }),
  companyReviews: (employerId: number) => request<CompanyReviews>(`/reviews/company/${employerId}`),
  myCompanyReviews: () => request<CompanyReviews>('/reviews/my-company'),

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
  applicants: (id: number, filters: ApplicantFilters = {}) =>
    request<Applicant[]>(`/opportunities/${id}/applications`, { params: filters as Params }),
  compare: (listingId: number, ids: number[]) => request<Comparison>(`/opportunities/${listingId}/compare`, { params: { ids } }),

  interviews: (opportunity_id?: number) => request<Interview[]>('/interviews', { params: { opportunity_id } }),
  invite: (application_id: number, body: InterviewInput) =>
    request<Interview>('/interviews', { method: 'POST', body: { application_id, ...body } }),
  offerNewTimes: (id: number, slots: string[], note: string | null) =>
    request<Interview>(`/interviews/${id}/slots`, { method: 'POST', body: { slots, note } }),
  confirmInterview: (id: number, slot_id: number) =>
    request<Interview>(`/interviews/${id}/confirm`, { method: 'POST', body: { slot_id } }),
  askOtherTimes: (id: number, message: string) =>
    request<Interview>(`/interviews/${id}/reschedule`, { method: 'POST', body: { message } }),
  cancelInterview: (id: number, reason: string | null) =>
    request<Interview>(`/interviews/${id}/cancel`, { method: 'POST', body: { reason } }),
  completeInterview: (id: number) => request<Interview>(`/interviews/${id}/complete`, { method: 'POST' }),

  placements: () => request<Placement[]>('/feedback/placements'),
  giveFeedback: (body: FeedbackInput) => request<Feedback>('/feedback', { method: 'POST', body }),
  myFeedback: () => request<Feedback[]>('/feedback/me'),
  setFeedbackVisible: (id: number, visible: boolean) =>
    request<Feedback>(`/feedback/${id}/visibility`, { method: 'PATCH', body: { visible } }),

  calendar: (start: string, end: string) => request<CalendarEvent[]>('/calendar', { params: { start, end } }),
  calendarFile: () => request<Blob>('/calendar.ics', { raw: true }),
  calendarFeed: () => request<CalendarFeed>('/calendar/feed'),
  makeCalendarFeed: () => request<CalendarFeed>('/calendar/feed', { method: 'POST' }),
  stopCalendarFeed: () => request<CalendarFeed>('/calendar/feed', { method: 'DELETE' }),

  notifications: () => request<Notifications>('/notifications'),
  readNotification: (id: number) => request<void>(`/notifications/${id}/read`, { method: 'POST' }),
  readAllNotifications: () => request<void>('/notifications/read', { method: 'POST' }),
  setStatus: (applicationId: number, status: ApplicationStatus) =>
    request<Application>(`/applications/${applicationId}/status`, { method: 'PATCH', body: { status } }),

  adminListings: (status: string) => request<FullListing[]>('/admin/listings', { params: { status } }),
  adminDecide: (id: number, action: 'approve' | 'remove', reason?: string) =>
    request<FullListing>(`/admin/listings/${id}`, { method: 'PATCH', body: { action, reason } }),
}
