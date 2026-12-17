import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { isAdminSite } from './site'
import { AuthProvider, HOME, useAuth } from './auth'
import { PortalLayout } from './components/Layout'
import { ToastProvider } from './components/toast'
import Landing from './pages/Landing'
import Login from './pages/Login'
import Register from './pages/Register'
import StudentDashboard from './pages/student/Dashboard'
import Opportunities from './pages/student/Opportunities'
import OpportunityDetails from './pages/student/OpportunityDetails'
import MyApplications from './pages/student/MyApplications'
import StudentProfile from './pages/student/Profile'
import EmployerDashboard from './pages/employer/Dashboard'
import MyListings from './pages/employer/MyListings'
import ListingForm from './pages/employer/ListingForm'
import ListingDetails from './pages/employer/ListingDetails'
import WriteReview from './pages/student/WriteReview'
import MyGrowth from './pages/student/MyGrowth'
import CvBuilder from './pages/student/CvBuilder'
import PublicPortfolio from './pages/PublicPortfolio'
import CompanyReviews from './pages/CompanyReviews'
import Applicants from './pages/employer/Applicants'
import Compare from './pages/employer/Compare'
import EmployerFeedback from './pages/employer/Feedback'
import Interviews from './pages/Interviews'
import Calendar from './pages/Calendar'
import CompanyProfile from './pages/employer/CompanyProfile'
import AdminListings from './pages/admin/Listings'
import AdminDashboard from './pages/admin/Dashboard'
import AdminUsers from './pages/admin/Users'
import DevMailbox from './pages/DevMailbox'
import { CheckEmail, ForgotPassword, ResetPassword, VerifyEmail } from './pages/auth/EmailPages'

/** Public pages send an already logged-in user straight to their own home page. */
function PublicOnly({ children }: { children: React.ReactNode }) {
  const { session } = useAuth()
  return session ? <Navigate to={HOME[session.role]} replace /> : <>{children}</>
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <ToastProvider>
          <Routes>
            <Route path="/" element={isAdminSite() ? <Navigate to="/login" replace /> : <Landing />} />
            <Route path="/login" element={<PublicOnly><Login /></PublicOnly>} />
            <Route path="/p/:slug" element={<PublicPortfolio />} />
            <Route path="/check-email" element={<CheckEmail />} />
            <Route path="/verify-email" element={<VerifyEmail />} />
            <Route path="/forgot-password" element={<PublicOnly><ForgotPassword /></PublicOnly>} />
            <Route path="/reset-password" element={<ResetPassword />} />
            <Route path="/dev/mailbox" element={<DevMailbox />} />
            <Route path="/register" element={isAdminSite() ? <Navigate to="/login" replace /> : <PublicOnly><Register /></PublicOnly>} />

            <Route path="/student" element={<PortalLayout role="student" />}>
              <Route index element={<StudentDashboard />} />
              <Route path="opportunities" element={<Opportunities />} />
              <Route path="opportunities/:id" element={<OpportunityDetails />} />
              <Route path="applications" element={<MyApplications />} />
              <Route path="applications/:id/review" element={<WriteReview />} />
              <Route path="interviews" element={<Interviews viewer="student" />} />
              <Route path="calendar" element={<Calendar viewer="student" />} />
              <Route path="growth" element={<MyGrowth />} />
              <Route path="cv" element={<CvBuilder />} />
              <Route path="companies/:id/reviews" element={<CompanyReviews />} />
              <Route path="profile" element={<StudentProfile />} />
            </Route>

            <Route path="/employer" element={<PortalLayout role="employer" />}>
              <Route index element={<EmployerDashboard />} />
              <Route path="listings" element={<MyListings />} />
              <Route path="post" element={<ListingForm />} />
              <Route path="listings/:id" element={<ListingDetails />} />
              <Route path="listings/:id/edit" element={<ListingForm />} />
              <Route path="applicants" element={<Applicants />} />
              <Route path="applicants/compare" element={<Compare />} />
              <Route path="interviews" element={<Interviews viewer="employer" />} />
              <Route path="calendar" element={<Calendar viewer="employer" />} />
              <Route path="feedback" element={<EmployerFeedback />} />
              <Route path="company" element={<CompanyProfile />} />
              <Route path="reviews" element={<CompanyReviews own />} />
            </Route>

            <Route path="/admin" element={<PortalLayout role="admin" />}>
              <Route index element={<AdminDashboard />} />
              <Route path="listings" element={<AdminListings />} />
              <Route path="users" element={<AdminUsers />} />
            </Route>

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </ToastProvider>
      </AuthProvider>
    </BrowserRouter>
  )
}
