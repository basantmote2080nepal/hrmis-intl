/** Admin-only host for the data-source registry (Ask-database sources). */
import { Database } from 'lucide-react';
import { Navigate } from 'react-router-dom';

import { useAuth } from '../auth/AuthProvider';
import { DataSourcesTab } from '../components/admin/DataSourcesTab';
import { PageHeader } from '../components/ui/page-header';

export function DataSourcesPage() {
  const { user } = useAuth();
  if (user && user.role !== 'super_admin') {
    return <Navigate to="/" replace />;
  }
  return (
    <section aria-label="data sources" className="mx-auto max-w-3xl">
      <PageHeader
        title="Data sources"
        description="Register databases the Ask-database assistant may query (read-only)."
        icon={Database}
      />
      <DataSourcesTab />
    </section>
  );
}
