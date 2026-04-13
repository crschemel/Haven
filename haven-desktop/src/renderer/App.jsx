import { Routes, Route, Navigate } from 'react-router-dom'
import { ToastProvider } from './context/ToastContext'
import { AuthProvider } from './context/AuthContext'
import { AppProvider } from './context/AppContext'

import LoginPage from './pages/LoginPage'
import SetupWizard from './pages/SetupWizard'
import AllSitesView from './pages/AllSitesView'
import SiteDashboard from './pages/SiteDashboard'
import CameraDetailPage from './pages/CameraDetailPage'
import SettingsLayout from './pages/settings/SettingsLayout'
import SiteManagement from './pages/settings/SiteManagement'
import CameraManagement from './pages/settings/CameraManagement'
import AlertRuleManagement from './pages/settings/AlertRuleManagement'
import UserManagement from './pages/settings/UserManagement'
import ApiKeyManagement from './pages/settings/ApiKeyManagement'
import GeneralSettings from './pages/settings/GeneralSettings'

import AuthGuard from './components/layout/AuthGuard'
import AdminGuard from './components/layout/AdminGuard'
import AppShell from './components/layout/AppShell'

export default function App() {
  return (
    <ToastProvider>
      <AuthProvider>
        <AppProvider>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/setup" element={<SetupWizard />} />
            <Route element={<AuthGuard />}>
              <Route element={<AppShell />}>
                <Route path="/" element={<Navigate to="/sites" />} />
                <Route path="/sites" element={<AllSitesView />} />
                <Route path="/sites/:siteId" element={<SiteDashboard />} />
                <Route path="/sites/:siteId/cameras/:cameraId" element={<CameraDetailPage />} />
                <Route element={<AdminGuard />}>
                  <Route path="/settings" element={<SettingsLayout />}>
                    <Route index element={<Navigate to="sites" />} />
                    <Route path="sites" element={<SiteManagement />} />
                    <Route path="cameras" element={<CameraManagement />} />
                    <Route path="alerts" element={<AlertRuleManagement />} />
                    <Route path="users" element={<UserManagement />} />
                    <Route path="api-keys" element={<ApiKeyManagement />} />
                    <Route path="general" element={<GeneralSettings />} />
                  </Route>
                </Route>
                <Route path="*" element={<Navigate to="/sites" />} />
              </Route>
            </Route>
          </Routes>
        </AppProvider>
      </AuthProvider>
    </ToastProvider>
  )
}
