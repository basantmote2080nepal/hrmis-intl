import { Route, Routes } from 'react-router-dom';

import { ProtectedRoute } from './auth/ProtectedRoute';
import { useAuth } from './auth/AuthProvider';
import { AppShell } from './components/layout/AppShell';
import { AuthLayout } from './components/layout/AuthLayout';
import { EmptyState } from './components/ui/empty-state';
import { PageHeader } from './components/ui/page-header';
import { Toaster } from './components/ui/toast';
import { TooltipProvider } from './components/ui/tooltip';
import { EntityProvider } from './features/entities/EntityProvider';
import { DashboardPage } from './features/dashboard/DashboardPage';
import { DirectoryPage } from './features/employees/DirectoryPage';
import { EmployeeProfilePage } from './features/employees/EmployeeProfilePage';
import { NotificationsPage } from './features/notifications/NotificationsPage';
import { PayRunWizardPage } from './features/payroll/PayRunWizardPage';
import { useI18n } from './i18n/I18nProvider';
import { AiChatPage } from './pages/AiChatPage';
import { DataSourcesPage } from './pages/DataSourcesPage';
import { DocumentsPage } from './pages/DocumentsPage';
import { ForgotPasswordPage } from './pages/ForgotPasswordPage';
import { LoginPage } from './pages/LoginPage';
import { MePage } from './pages/MePage';
import { RegisterPage } from './pages/RegisterPage';
import { ResetPasswordPage } from './pages/ResetPasswordPage';
import { SessionsPage } from './pages/SessionsPage';

function ComingSoon({ title }: { title: string }) {
  const { t } = useI18n();
  return (
    <>
      <PageHeader title={title} />
      <EmptyState title={t('placeholder_coming_soon')} />
    </>
  );
}

export function App() {
  const { user } = useAuth();
  const { t } = useI18n();

  const routes = (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      <Route element={<ProtectedRoute />}>
        <Route path="/" element={<DashboardPage />} />
        <Route path="/people" element={<DirectoryPage />} />
        <Route path="/people/:employeeId" element={<EmployeeProfilePage />} />
        <Route path="/notifications" element={<NotificationsPage />} />
        <Route path="/payroll" element={<PayRunWizardPage />} />
        <Route path="/time" element={<ComingSoon title={t('nav_time_leave')} />} />
        <Route path="/compliance" element={<ComingSoon title={t('nav_compliance')} />} />
        <Route path="/documents" element={<DocumentsPage />} />
        <Route path="/ai" element={<AiChatPage />} />
        <Route path="/data-sources" element={<DataSourcesPage />} />
        <Route path="/me" element={<MePage />} />
        <Route path="/sessions" element={<SessionsPage />} />
      </Route>
    </Routes>
  );

  return (
    <TooltipProvider delayDuration={200}>
      {user ? (
        <EntityProvider>
          <AppShell>{routes}</AppShell>
        </EntityProvider>
      ) : (
        <AuthLayout>{routes}</AuthLayout>
      )}
      <Toaster />
    </TooltipProvider>
  );
}
