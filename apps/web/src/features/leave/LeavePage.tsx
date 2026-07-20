import {
  getLeaveRequestsListInfiniteQueryKey,
  useEmployeesList,
  useLeaveRequestsApprove,
  useLeaveRequestsCancel,
  useLeaveRequestsCreate,
  useLeaveRequestsListInfinite,
  useLeaveRequestsReject,
  useLeaveTypesList,
  type CursorPageLeaveRequestRead,
  type LeaveRequestRead,
} from '@app/contracts';
import { useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import {
  Badge,
  Button,
  Dialog,
  DialogContent,
  DialogFooter,
  DialogTitle,
  DialogTrigger,
  Field,
  Input,
  PageHeader,
  Select,
  Skeleton,
  Table,
  TBody,
  TD,
  TH,
  THead,
  TR,
  Tabs,
  TabsList,
  TabsTrigger,
  toast,
} from '../../components/ui';
import { useAuth } from '../../auth/AuthProvider';
import { useEntity } from '../entities/EntityProvider';
import { useI18n } from '../../i18n/I18nProvider';

const STATUS_TONE = {
  pending: 'neutral',
  approved: 'success',
  rejected: 'danger',
  cancelled: 'warning',
} as const;

const APPROVER_ROLES = ['super_admin', 'hr_manager', 'ops_manager'];

export function LeavePage() {
  const { entityId } = useEntity();
  const { user } = useAuth();
  const { t } = useI18n();
  const queryClient = useQueryClient();
  const [status, setStatus] = useState('all');

  const canApprove = APPROVER_ROLES.includes(user?.role ?? '');
  const statusParam = status === 'all' ? undefined : (status as LeaveRequestRead['status']);

  const requests = useLeaveRequestsListInfinite(
    { limit: 20, status: statusParam },
    {
      query: {
        initialPageParam: undefined,
        getNextPageParam: (last: CursorPageLeaveRequestRead) => last.next_cursor ?? undefined,
      },
    },
  );
  const employees = useEmployeesList(
    { limit: 100, legal_entity_id: entityId ?? undefined },
    { query: { enabled: entityId !== null } },
  );
  const types = useLeaveTypesList({ limit: 50 });

  const invalidate = () =>
    void queryClient.invalidateQueries({ queryKey: getLeaveRequestsListInfiniteQueryKey() });
  const onError = (err: unknown) => {
    const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
    toast.error(detail ?? 'Request failed');
  };

  const approve = useLeaveRequestsApprove({ mutation: { onSuccess: invalidate, onError } });
  const reject = useLeaveRequestsReject({ mutation: { onSuccess: invalidate, onError } });
  const cancel = useLeaveRequestsCancel({ mutation: { onSuccess: invalidate, onError } });

  const empName = new Map(
    (employees.data?.items ?? []).map((e) => [e.id, `${e.first_name} ${e.last_name}`]),
  );
  const typeName = new Map((types.data?.items ?? []).map((lt) => [lt.id, lt.name]));

  const items: LeaveRequestRead[] = requests.data?.pages.flatMap((p) => p.items) ?? [];
  const tabs = ['all', 'pending', 'approved', 'rejected', 'cancelled'] as const;

  return (
    <>
      <PageHeader
        title={t('leave_title')}
        actions={
          <NewRequestDialog
            entityId={entityId}
            onCreated={invalidate}
            onError={onError}
            employees={employees.data?.items ?? []}
            types={types.data?.items ?? []}
          />
        }
      />

      <Tabs value={status} onValueChange={setStatus} className="mb-4">
        <TabsList>
          {tabs.map((tab) => (
            <TabsTrigger key={tab} value={tab}>
              {tab === 'all' ? t('leave_all') : t(`leave_status_${tab}` as const)}
            </TabsTrigger>
          ))}
        </TabsList>
      </Tabs>

      {requests.isPending ? (
        <Skeleton className="h-64 w-full" />
      ) : items.length === 0 ? (
        <p className="text-sm text-muted">{t('leave_none')}</p>
      ) : (
        <div className="overflow-x-auto rounded-lg border border-border bg-surface">
          <Table>
            <THead>
              <TR>
                <TH>{t('leave_employee')}</TH>
                <TH>{t('leave_type')}</TH>
                <TH>{t('leave_from')}</TH>
                <TH>{t('leave_to')}</TH>
                <TH>Days</TH>
                <TH>Status</TH>
                <TH />
              </TR>
            </THead>
            <TBody>
              {items.map((r) => (
                <TR key={r.id}>
                  <TD>{empName.get(r.employee_id) ?? r.employee_id.slice(0, 8)}</TD>
                  <TD>{typeName.get(r.leave_type_id) ?? '—'}</TD>
                  <TD>{r.start_date}</TD>
                  <TD>{r.end_date}</TD>
                  <TD>{r.days}</TD>
                  <TD>
                    <Badge tone={STATUS_TONE[r.status]}>{t(`leave_status_${r.status}` as const)}</Badge>
                  </TD>
                  <TD>
                    {r.status === 'pending' ? (
                      <div className="flex justify-end gap-1.5">
                        {canApprove ? (
                          <>
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => approve.mutate({ requestId: r.id })}
                            >
                              {t('leave_approve')}
                            </Button>
                            <Button
                              size="sm"
                              variant="outline"
                              className="text-danger"
                              onClick={() => reject.mutate({ requestId: r.id })}
                            >
                              {t('leave_reject')}
                            </Button>
                          </>
                        ) : null}
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => cancel.mutate({ requestId: r.id })}
                        >
                          {t('leave_cancel')}
                        </Button>
                      </div>
                    ) : null}
                  </TD>
                </TR>
              ))}
            </TBody>
          </Table>
        </div>
      )}
      {requests.hasNextPage ? (
        <Button
          variant="secondary"
          size="sm"
          className="mt-3"
          onClick={() => void requests.fetchNextPage()}
          isLoading={requests.isFetchingNextPage}
        >
          Load more
        </Button>
      ) : null}
    </>
  );
}

type DialogProps = {
  entityId: string | null;
  onCreated: () => void;
  onError: (err: unknown) => void;
  employees: Array<{ id: string; first_name: string; last_name: string }>;
  types: Array<{ id: string; name: string }>;
};

function NewRequestDialog({ entityId, onCreated, onError, employees, types }: DialogProps) {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  const [employeeId, setEmployeeId] = useState('');
  const [typeId, setTypeId] = useState('');
  const [start, setStart] = useState('');
  const [end, setEnd] = useState('');
  const [reason, setReason] = useState('');

  const create = useLeaveRequestsCreate({
    mutation: {
      onSuccess: () => {
        onCreated();
        setOpen(false);
        setStart('');
        setEnd('');
        setReason('');
      },
      onError,
    },
  });

  const submit = () => {
    create.mutate({
      data: {
        employee_id: employeeId,
        leave_type_id: typeId,
        start_date: start,
        end_date: end,
        reason,
      },
    });
  };

  const disabled = !employeeId || !typeId || !start || !end || entityId === null;

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button size="sm">{t('leave_new_request')}</Button>
      </DialogTrigger>
      <DialogContent>
        <DialogTitle>{t('leave_new_request')}</DialogTitle>
        <div className="mt-4 flex flex-col gap-3">
          <Field label={t('leave_employee')}>
            <Select value={employeeId} onChange={(e) => setEmployeeId(e.target.value)}>
              <option value="">—</option>
              {employees.map((emp) => (
                <option key={emp.id} value={emp.id}>
                  {emp.first_name} {emp.last_name}
                </option>
              ))}
            </Select>
          </Field>
          <Field label={t('leave_type')}>
            <Select value={typeId} onChange={(e) => setTypeId(e.target.value)}>
              <option value="">—</option>
              {types.map((lt) => (
                <option key={lt.id} value={lt.id}>
                  {lt.name}
                </option>
              ))}
            </Select>
          </Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label={t('leave_from')}>
              <Input type="date" value={start} onChange={(e) => setStart(e.target.value)} />
            </Field>
            <Field label={t('leave_to')}>
              <Input type="date" value={end} onChange={(e) => setEnd(e.target.value)} />
            </Field>
          </div>
          <Field label={t('leave_reason')}>
            <Input value={reason} onChange={(e) => setReason(e.target.value)} />
          </Field>
        </div>
        <DialogFooter>
          <Button onClick={submit} disabled={disabled} isLoading={create.isPending}>
            {t('leave_submit')}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
