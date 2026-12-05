import { BrowserRouter, Route, Routes } from 'react-router-dom'

import { AppShell } from './components/AppShell'
import { AuthProvider } from './features/auth/AuthContext'
import { LoginPage } from './features/auth/LoginPage'
import { ProtectedRoute } from './features/auth/ProtectedRoute'
import { RegisterPage } from './features/auth/RegisterPage'
import { UnauthorizedPage } from './features/auth/UnauthorizedPage'
import { MarketplaceHomePage } from './features/home/MarketplaceHomePage'
import { StatusPage } from './features/home/StatusPage'
import { LanguageProvider } from './features/i18n/LanguageContext'
import { ListingDetailPage } from './features/listings/ListingDetailPage'
import { ThemeProvider } from './features/theme/ThemeContext'
import { ProfilePage } from './features/users/ProfilePage'
import { RoleWorkspacePage } from './features/workspaces/RoleWorkspacePage'

export default function App() {
  return (
    <ThemeProvider>
      <LanguageProvider>
        <BrowserRouter>
          <AuthProvider>
            <AppShell>
              <Routes>
                <Route path="/" element={<MarketplaceHomePage />} />
                <Route path="/status" element={<StatusPage />} />
                <Route path="/login" element={<LoginPage />} />
                <Route path="/register" element={<RegisterPage />} />
                <Route
                  path="/farmer"
                  element={
                    <ProtectedRoute allowedRoles={['farmer']}>
                      <RoleWorkspacePage role="farmer" />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/consumer"
                  element={
                    <ProtectedRoute allowedRoles={['consumer']}>
                      <RoleWorkspacePage role="consumer" />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/admin"
                  element={
                    <ProtectedRoute allowedRoles={['admin']}>
                      <RoleWorkspacePage role="admin" />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/profile"
                  element={
                    <ProtectedRoute>
                      <ProfilePage />
                    </ProtectedRoute>
                  }
                />
                <Route path="/listings/:listingId" element={<ListingDetailPage />} />
                <Route path="/unauthorized" element={<UnauthorizedPage />} />
              </Routes>
            </AppShell>
          </AuthProvider>
        </BrowserRouter>
      </LanguageProvider>
    </ThemeProvider>
  )
}
