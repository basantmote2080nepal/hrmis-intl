import { useLegalEntitiesDashboard, type ExpiringDocumentRead } from '@app/contracts';
import { Link } from 'react-router-dom';

import { Badge, EmptyState, PageHeader, Skeleton } from '../../components/ui';
import { useEntity } from '../entities/EntityProvider';
import { useI18n } from '../../i18n/I18nProvider';
import { DOCUMENT_TYPE_LABEL } from '../../lib/jurisdiction';
import type { MessageKey } from '../../i18n/strings';

type GroupKey = 'expired' | 'critical' | 'warning' | 'upcoming';

const GROUPS: Array<{ key: GroupKey; label: MessageKey; tone: 'danger' | 'warning' | 'neutral' }> = [
  { key: 'expired', label: 'compliance_expired', tone: 'danger' },
  { key: 'critical', label: 'compliance_critical', tone: 'danger' },
  { key: 'warning', label: 'compliance_warning', tone: 'warning' },
  { key: 'upcoming', label: 'compliance_upcoming', tone: 'neutral' },
];

function groupOf(days: number): GroupKey {
  if (days < 0) return 'expired';
  if (days <= 14) return 'critical';
  if (days <= 30) return 'warning';
  return 'upcoming';
}

export function CompliancePage() {
  const { entityId } = useEntity();
  const { t } = useI18n();
  const { data, isLoading } = useLegalEntitiesDashboard(entityId ?? '', {
    query: { enabled: entityId !== null },
  });

  if (isLoading || !data) {
    return (
      <>
        <PageHeader title={t('compliance_title')} />
        <Skeleton className="h-40 w-full" />
      </>
    );
  }

  const buckets: Record<GroupKey, ExpiringDocumentRead[]> = {
    expired: [],
    critical: [],
    warning: [],
    upcoming: [],
  };
  for (const doc of data.expiring_documents) buckets[groupOf(doc.days_remaining)].push(doc);
  const total = data.expiring_documents.length;

  return (
    <>
      <PageHeader title={t('compliance_title')} description={data.entity_name} />

      {total === 0 ? (
        <EmptyState title={t('compliance_all_clear')} />
      ) : (
        <>
          <div className="mb-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
            {GROUPS.map((group) => (
              <div key={group.key} className="rounded-lg border border-border bg-surface p-5">
                <p className="text-[13px] text-muted">{t(group.label)}</p>
                <p className="mt-2 text-2xl font-medium">{buckets[group.key].length}</p>
              </div>
            ))}
          </div>

          <div className="flex flex-col gap-6">
            {GROUPS.filter((g) => buckets[g.key].length > 0).map((group) => (
              <section key={group.key} className="rounded-lg border border-border bg-surface p-5">
                <h2 className="mb-2 text-sm font-semibold">{t(group.label)}</h2>
                <ul className="divide-y divide-border">
                  {buckets[group.key].map((doc, i) => (
                    <li
                      key={`${doc.employee_id}-${doc.document_type}-${i}`}
                      className="flex items-center justify-between gap-3 py-3"
                    >
                      <div className="flex items-center gap-3">
                        <Badge tone="primary">
                          {DOCUMENT_TYPE_LABEL[doc.document_type] ?? doc.document_type}
                        </Badge>
                        <Link
                          to={`/people/${doc.employee_id}`}
                          className="text-sm text-fg hover:underline"
                        >
                          {doc.employee_name}
                        </Link>
                      </div>
                      <Badge tone={group.tone}>
                        {doc.days_remaining < 0
                          ? `${Math.abs(doc.days_remaining)}d overdue`
                          : `${doc.days_remaining}d`}
                      </Badge>
                    </li>
                  ))}
                </ul>
              </section>
            ))}
          </div>
        </>
      )}
    </>
  );
}
