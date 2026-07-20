import { useLegalEntitiesDashboard } from '@app/contracts';

import { Skeleton } from '../../components/ui';
import { useEntity } from '../entities/EntityProvider';
import { useI18n } from '../../i18n/I18nProvider';
import { JURISDICTION_LABEL } from '../../lib/jurisdiction';
import { formatFilsAsAed } from '../../lib/money';
import { EosPanel } from './EosPanel';
import { ExpiringDocsList } from './ExpiringDocsList';
import { MetricCard } from './MetricCard';

function payrunBadgeTone(badge: string): 'warning' | 'primary' {
  // "SIF ready" (mainland WPS) → amber; "Bank transfer" (DIFC) → blue.
  return badge === 'SIF ready' ? 'warning' : 'primary';
}

export function DashboardPage() {
  const { entityId, activeEntity } = useEntity();
  const { t } = useI18n();
  const { data, isLoading } = useLegalEntitiesDashboard(entityId ?? '', {
    query: { enabled: entityId !== null },
  });

  if (isLoading || !data) {
    return (
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {Array.from({ length: 4 }).map((_, i) => (
          <Skeleton key={i} className="h-28" />
        ))}
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-4">
      <div>
        <h1 className="text-xl font-semibold">{data.entity_name}</h1>
        <p className="text-sm text-muted">{JURISDICTION_LABEL[data.jurisdiction]}</p>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard label={t('metric_active_employees')} value={String(data.headcount)} />
        <MetricCard
          label={t('metric_current_payrun')}
          value={formatFilsAsAed(data.payrun_gross_fils)}
          badge={{ text: data.payrun_badge, tone: payrunBadgeTone(data.payrun_badge) }}
        />
        <MetricCard
          label={t('metric_docs_expiring')}
          value={String(data.expiring_count)}
          valueTone="danger"
        />
        <MetricCard
          label={data.fourth_metric_label}
          value={data.fourth_metric_value}
          sublabel={data.fourth_metric_sublabel}
          progress={data.fourth_metric_progress}
        />
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[1.4fr_1fr]">
        <section className="rounded-lg border border-border bg-surface p-5">
          <h2 className="mb-1 text-sm font-semibold">{t('section_expiring_documents')}</h2>
          <ExpiringDocsList documents={data.expiring_documents} />
        </section>
        <section className="rounded-lg border border-border bg-surface p-5">
          <h2 className="mb-4 text-sm font-semibold">{t('section_eos_liability')}</h2>
          <EosPanel rows={data.eos_rows} />
        </section>
      </div>

      {activeEntity ? <span className="sr-only">{activeEntity.name}</span> : null}
    </div>
  );
}
