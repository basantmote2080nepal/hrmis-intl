import { Route, Routes } from 'react-router-dom';

import { ProtectedRoute } from './auth/ProtectedRoute';
import { useAuth } from './auth/AuthProvider';
import { AppShell } from './components/layout/AppShell';
import { AuthLayout } from './components/layout/AuthLayout';
import { Toaster } from './components/ui/toast';
import { TooltipProvider } from './components/ui/tooltip';
import { AiChatPage } from './pages/AiChatPage';
import { DataSourcesPage } from './pages/DataSourcesPage';
import { DocumentsPage } from './pages/DocumentsPage';
import { ForgotPasswordPage } from './pages/ForgotPasswordPage';
import { HomePage } from './pages/HomePage';
import { LoginPage } from './pages/LoginPage';
import { MePage } from './pages/MePage';
import { RegisterPage } from './pages/RegisterPage';
import { ResetPasswordPage } from './pages/ResetPasswordPage';
import { SessionsPage } from './pages/SessionsPage';

export function App() {
  const { user } = useAuth();

  const routes = (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      <Route element={<ProtectedRoute />}>
        <Route path="/" element={<HomePage />} />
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
      {user ? <AppShell>{routes}</AppShell> : <AuthLayout>{routes}</AuthLayout>}
      <Toaster />
    </TooltipProvider>
  );
}
