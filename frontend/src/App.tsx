import { useEffect } from 'react'
import { Navigate, Outlet, Route, Routes, useNavigate } from 'react-router'
import { MapView } from './features/maps/components/MapView'
import { DiagnosisPage } from './features/diagnosis/components/DiagnosisPage'
import { RiskView } from './features/weather/components/RiskView'
import { AlertsPage } from './features/alerts/components/AlertsPage'
import { LoginPage } from './features/auth/components/LoginPage'
import { ForgotPasswordPage } from './features/auth/components/ForgotPasswordPage'
import { ResetPasswordPage } from './features/auth/components/ResetPasswordPage'
import { useAuthStore } from './features/auth/store/authStore'
import { ProfilePage } from './features/profile/components/ProfilePage'
import { PlansPage } from './features/subscription/components/PlansPage'
import { useDemoSubscriptionStore } from './features/subscription/store/demoSubscriptionStore'
import { MainLayout } from './layouts/MainLayout'
import { SESSION_EXPIRED_EVENT } from './lib/apiClient'
import { ComponentGalleryPage } from './dev/ComponentGalleryPage'

function RequireAuth() {
  const token = useAuthStore((state) => state.token)

  return token ? <Outlet /> : <Navigate to="/login" replace />
}

export default function App() {
  const navigate = useNavigate()

  useEffect(() => {
    const handleSessionExpired = () => {
      useDemoSubscriptionStore.getState().reset()
      navigate('/login', { replace: true, state: { sessionExpired: true } })
    }
    window.addEventListener(SESSION_EXPIRED_EVENT, handleSessionExpired)

    return () => window.removeEventListener(SESSION_EXPIRED_EVENT, handleSessionExpired)
  }, [navigate])

  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      {import.meta.env.DEV && <Route path="/dev/components" element={<ComponentGalleryPage />} />}
      <Route element={<RequireAuth />}>
        <Route element={<MainLayout />}>
          <Route index element={<MapView />} />
          <Route path="/risk" element={<RiskView />} />
          <Route path="/diagnosis" element={<DiagnosisPage />} />
          <Route path="/alerts" element={<AlertsPage />} />
          <Route path="/profile" element={<ProfilePage />} />
          <Route path="/plans" element={<PlansPage />} />
        </Route>
      </Route>
    </Routes>
  )
}
