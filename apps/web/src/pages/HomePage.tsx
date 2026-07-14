import { Home } from 'lucide-react';
import { Link } from 'react-router-dom';

import { useAuth } from '../auth/AuthProvider';
import { Card, CardContent } from '../components/ui/card';
import { PageHeader } from '../components/ui/page-header';

export function HomePage() {
  const { user } = useAuth();
  const displayName = user?.full_name || user?.email || 'there';

  return (
    <section aria-label="home" className="mx-auto max-w-2xl">
      <PageHeader title={`Welcome, ${displayName}`} icon={Home} />
      <Card>
        <CardContent className="space-y-3 py-6 text-sm text-fg">
          <p>
            This is the full-stack AI-app starter. You are signed in — the{' '}
            <code className="rounded bg-surface-2 px-1">auth</code> reference domain (login,
            sessions, profile) is wired end to end across the API, web, and mobile apps.
          </p>
          <p className="text-muted">
            Add your first feature by copying the auth domain&apos;s shape — see{' '}
            <code className="rounded bg-surface-2 px-1">docs/adding-a-domain.md</code>. Manage your{' '}
            <Link to="/sessions" className="font-medium text-brand-blue">
              active sessions
            </Link>{' '}
            or edit your{' '}
            <Link to="/me" className="font-medium text-brand-blue">
              profile
            </Link>
            .
          </p>
        </CardContent>
      </Card>
    </section>
  );
}
