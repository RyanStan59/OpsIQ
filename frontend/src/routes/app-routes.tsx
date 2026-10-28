import { Navigate, Route, Routes } from 'react-router';
import { AuthProvider } from '../auth/auth-provider';
import { ProtectedRoute } from '../auth/protected-route';
import { LoginPage } from '../pages/login';
import { AppLayout } from '../components/layout/app-layout';
import { Dashboard } from '../pages/dashboard';
import { NotFoundPage, PlaceholderPage } from '../pages/placeholder';
import { TicketsPage } from '../pages/tickets';
import { navigation } from './navigation';

export function AppRoutes() {
  return (
    <AuthProvider>
      <Routes>
        <Route path="login" element={<LoginPage />} />
        <Route element={<ProtectedRoute />}>
          <Route element={<AppLayout />}>
            <Route index element={<Navigate to="/dashboard" replace />} />
            <Route path="dashboard" element={<Dashboard />} />
            <Route path="tickets" element={<TicketsPage />} />
            {navigation
              .filter((item) => item.path !== '/dashboard' && item.path !== '/tickets')
              .map((item) => (
                <Route
                  key={item.path}
                  path={item.path}
                  element={<PlaceholderPage title={item.title} description={item.description} />}
                />
              ))}
            <Route path="*" element={<NotFoundPage />} />
          </Route>
        </Route>
      </Routes>
    </AuthProvider>
  );
}
