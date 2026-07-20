/* UI-ONLY pay-run wizard (Phase 3). There is no payroll backend yet: figures are
   derived client-side from the employee directory and the "generate" step is a
   staged animation. The real pay_run state machine is a later phase. */
import { useEmployeesList, useLegalEntitiesPolicies, type EmployeeRead } from '@app/contracts';
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';

import { Button, PageHeader, Skeleton } from '../../components/ui';
import { useEntity } from '../entities/EntityProvider';
import { useI18n } from '../../i18n/I18nProvider';
import { cn } from '../../lib/cn';
import { formatFilsAsAed } from '../../lib/money';

const GENERATE_DELAY_MS = 900;

function grossFils(employees: EmployeeRead[]): number {
  return employees.reduce(
    (sum, e) => sum + Number(e.basic_salary_fils ?? 0) + Number(e.allowances_fils ?? 0),
    0,
  );
}

export function PayRunWizardPage() {
  const { entityId, activeEntity } = useEntity();
  const { t } = useI18n();
  const navigate = useNavigate();
  const [step, setStep] = useState(0);
  const [sifBusy, setSifBusy] = useState(false);

  const enabled = entityId !== null;
  const policies = useLegalEntitiesPolicies(entityId ?? '', { query: { enabled } });
  const employeesQuery = useEmployeesList(
    { limit: 100, legal_entity_id: entityId ?? undefined },
    { query: { enabled } },
  );

  if (policies.isPending || employeesQuery.isPending || !policies.data || !employeesQuery.data) {
    return (
      <>
        <PageHeader title={t('payrun_title')} />
        <Skeleton className="h-64 w-full" />
      </>
    );
  }

  const employees = employeesQuery.data.items;
  const gross = grossFils(employees);
  const steps = [t('step_draft'), t('step_review'), t('step_generate'), t('step_confirm')];

  const handleGenerate = () => {
    setSifBusy(true);
    setTimeout(() => {
      setSifBusy(false);
      setStep(3);
    }, GENERATE_DELAY_MS);
  };

  return (
    <>
      <PageHeader title={`${t('payrun_title')} · ${activeEntity?.name ?? ''}`} />

      <ol className="mb-8 flex items-center gap-2" aria-label="pay run steps">
        {steps.map((label, index) => {
          const done = index < step;
          const active = index === step;
          return (
            <li key={label} className="flex items-center gap-2">
              <button
                type="button"
                disabled={index > step}
                onClick={() => index <= step && setStep(index)}
                className={cn(
                  'grid size-7 place-items-center rounded-full text-xs font-semibold',
                  done || active
                    ? 'bg-primary text-primary-fg'
                    : 'bg-surface-2 text-muted',
                  index > step && 'cursor-not-allowed',
                )}
                aria-current={active ? 'step' : undefined}
              >
                {index + 1}
              </button>
              <span className={cn('text-sm', active ? 'font-medium text-fg' : 'text-muted')}>
                {label}
              </span>
              {index < steps.length - 1 ? <span className="mx-1 h-px w-8 bg-border" /> : null}
            </li>
          );
        })}
      </ol>

      <div className="rounded-lg border border-border bg-surface p-6">
        {step === 0 ? (
          <div className="flex flex-col gap-4">
            <div className="grid grid-cols-3 gap-4">
              <Stat label="Pay period" value={new Date().toLocaleDateString('en-US', { month: 'long', year: 'numeric' })} />
              <Stat label="Employees" value={String(employees.length)} />
              <Stat label="Gross total" value={formatFilsAsAed(String(gross))} />
            </div>
            <Button className="w-fit" onClick={() => setStep(1)}>
              {t('wizard_start_review')}
            </Button>
          </div>
        ) : null}

        {step === 1 ? (
          <div className="flex flex-col gap-4">
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-start text-muted">
                    <th className="py-2 text-start font-medium">Employee</th>
                    <th className="py-2 text-end font-medium">Basic</th>
                    <th className="py-2 text-end font-medium">Allowances</th>
                    <th className="py-2 text-end font-medium">Gross</th>
                  </tr>
                </thead>
                <tbody>
                  {employees.map((e) => (
                    <tr key={e.id} className="border-t border-border">
                      <td className="py-2">{e.first_name} {e.last_name}</td>
                      <td className="py-2 text-end">{formatFilsAsAed(e.basic_salary_fils ?? '0')}</td>
                      <td className="py-2 text-end">{formatFilsAsAed(e.allowances_fils ?? '0')}</td>
                      <td className="py-2 text-end">
                        {formatFilsAsAed(String(Number(e.basic_salary_fils ?? 0) + Number(e.allowances_fils ?? 0)))}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="flex justify-end gap-2">
              <Button variant="secondary" onClick={() => setStep(0)}>
                {t('wizard_back')}
              </Button>
              <Button onClick={() => setStep(2)}>{t('wizard_continue')}</Button>
            </div>
          </div>
        ) : null}

        {step === 2 ? (
          <div className="flex flex-col items-center gap-4 py-6 text-center">
            <p className="text-sm text-muted">
              {employees.length} employees · {formatFilsAsAed(String(gross))}
            </p>
            <Button onClick={handleGenerate} isLoading={sifBusy} className="min-w-56">
              {sifBusy ? 'Generating…' : policies.data.wizard_generate_label}
            </Button>
          </div>
        ) : null}

        {step === 3 ? (
          <div className="flex flex-col items-center gap-4 py-6 text-center">
            <div className="flex items-center gap-2">
              <span className="size-2.5 rounded-full bg-success" aria-hidden />
              <span className="font-medium">{policies.data.wizard_generate_label} confirmed</span>
            </div>
            <p className="text-sm text-muted">
              {employees.length} employees · {formatFilsAsAed(String(gross))}
            </p>
            <Button onClick={() => navigate('/')}>{t('wizard_complete')}</Button>
          </div>
        ) : null}
      </div>
    </>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-border bg-surface-2 p-4">
      <p className="text-[13px] text-muted">{label}</p>
      <p className="mt-1 text-lg font-medium">{value}</p>
    </div>
  );
}
