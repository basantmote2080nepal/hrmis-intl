import { useEmployeesBenefit, useEmployeesGet, type EmployeeRead } from '@app/contracts';
import { ArrowLeft } from 'lucide-react';
import { Link, useParams } from 'react-router-dom';

import { Avatar, Badge, buttonVariants, Skeleton } from '../../components/ui';
import { useI18n } from '../../i18n/I18nProvider';
import { DOCUMENT_TYPE_LABEL, expirySeverity } from '../../lib/jurisdiction';

const SEVERITY_TONE = { danger: 'danger', amber: 'warning', neutral: 'neutral' } as const;

function LabelValue({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between gap-3 py-2">
      <span className="text-sm text-muted">{label}</span>
      <span className="text-sm font-medium text-fg">{value}</span>
    </div>
  );
}

function daysUntil(dateStr: string): number {
  const ms = new Date(dateStr).getTime() - Date.now();
  return Math.round(ms / (1000 * 60 * 60 * 24));
}

function DocumentCard({ type, date }: { type: string; date: string }) {
  const days = daysUntil(date);
  return (
    <div className="rounded-lg border border-border bg-surface p-4">
      <Badge tone="primary">{DOCUMENT_TYPE_LABEL[type] ?? type}</Badge>
      <p className="mt-2 text-sm text-fg">{new Date(date).toLocaleDateString()}</p>
      <div className="mt-2">
        <Badge tone={SEVERITY_TONE[expirySeverity(days)]}>
          {days < 0 ? `${Math.abs(days)}d overdue` : `${days}d`}
        </Badge>
      </div>
    </div>
  );
}

function documentEntries(emp: EmployeeRead): Array<{ type: string; date: string }> {
  const fields: Array<[string, string | null]> = [
    ['visa', emp.visa_expiry_date],
    ['emirates_id', emp.emirates_id_expiry_date],
    ['labour_card', emp.labour_card_expiry_date],
    ['passport', emp.passport_expiry_date],
  ];
  return fields
    .filter((entry): entry is [string, string] => entry[1] !== null)
    .map(([type, date]) => ({ type, date }));
}

export function EmployeeProfilePage() {
  const { employeeId = '' } = useParams();
  const { t } = useI18n();
  const employee = useEmployeesGet(employeeId, { query: { enabled: employeeId !== '' } });
  const benefit = useEmployeesBenefit(employeeId, { query: { enabled: employeeId !== '' } });

  if (employee.isPending || !employee.data) {
    return <Skeleton className="h-72 w-full" />;
  }

  const emp = employee.data;
  const docs = documentEntries(emp);

  return (
    <div className="flex flex-col gap-6">
      <Link to="/people" className={buttonVariants({ variant: 'ghost', size: 'sm' }) + ' w-fit'}>
        <ArrowLeft className="size-4" aria-hidden /> {t('back_to_directory')}
      </Link>

      <div className="flex items-center gap-4">
        <Avatar name={`${emp.first_name} ${emp.last_name}`} className="size-16 text-lg" />
        <div>
          <h1 className="text-xl font-semibold">
            {emp.first_name} {emp.last_name}
          </h1>
          <p className="text-sm text-muted">{emp.designation || emp.employee_no}</p>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <section className="rounded-lg border border-border bg-surface p-5">
          <h2 className="mb-2 text-sm font-semibold">{t('card_employment')}</h2>
          <LabelValue label={t('label_department')} value={emp.department || '—'} />
          <LabelValue label={t('label_contract')} value={emp.contract_type} />
          <LabelValue
            label={t('label_joined')}
            value={new Date(emp.date_joined).toLocaleDateString()}
          />
          <LabelValue label={t('label_nationality')} value={emp.nationality} />
        </section>

        <section className="rounded-lg border border-border bg-surface p-5">
          <h2 className="mb-2 text-sm font-semibold">
            {benefit.data ? benefit.data.title : 'Benefit'}
          </h2>
          {benefit.data ? (
            <>
              {benefit.data.employee_rate ? (
                <LabelValue label="Employee contribution" value={`${benefit.data.employee_rate}%`} />
              ) : null}
              {benefit.data.employer_rate ? (
                <LabelValue label="Employer contribution" value={`${benefit.data.employer_rate}%`} />
              ) : null}
              {!benefit.data.employee_rate && !benefit.data.employer_rate ? (
                <p className="text-sm text-muted">Accrues on the statutory 21-day rule.</p>
              ) : null}
            </>
          ) : (
            <Skeleton className="h-16 w-full" />
          )}
        </section>
      </div>

      <section>
        <h2 className="mb-3 text-sm font-semibold">{t('card_documents')}</h2>
        {docs.length === 0 ? (
          <p className="text-sm text-muted">No documents on file.</p>
        ) : (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {docs.map((doc) => (
              <DocumentCard key={doc.type} type={doc.type} date={doc.date} />
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
