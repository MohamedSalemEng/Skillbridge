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
import Applicants from './pages/employer/Applicants'
import CompanyProfile from './pages/employer/CompanyProfile'
import AdminListings from './pages/admin/Listings'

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
            <Route path="/register" element={isAdminSite() ? <Navigate to="/login" replace /> : <PublicOnly><Register /></PublicOnly>} />

            <Route path="/student" element={<PortalLayout role="student" />}>
              <Route index element={<StudentDashboard />} />
              <Route path="opportunities" element={<Opportunities />} />
              <Route path="opportunities/:id" element={<OpportunityDetails />} />
              <Route path="applications" element={<MyApplications />} />
              <Route path="profile" element={<StudentProfile />} />
            </Route>

            <Route path="/employer" element={<PortalLayout role="employer" />}>
              <Route index element={<EmployerDashboard />} />
              <Route path="listings" element={<MyListings />} />
              <Route path="post" element={<ListingForm />} />
              <Route path="listings/:id" element={<ListingDetails />} />
              <Route path="listings/:id/edit" element={<ListingForm />} />
              <Route path="applicants" element={<Applicants />} />
              <Route path="company" element={<CompanyProfile />} />
            </Route>

            <Route path="/admin" element={<PortalLayout role="admin" />}>
              <Route index element={<Navigate to="listings" replace />} />
              <Route path="listings" element={<AdminListings />} />
            </Route>

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </ToastProvider>
      </AuthProvider>
    </BrowserRouter>
  )
}
