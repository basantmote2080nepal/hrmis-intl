import {
  useEmployeesListInfinite,
  type CursorPageEmployeeRead,
  type EmployeeRead,
} from '@app/contracts';
import { useNavigate } from 'react-router-dom';

import { Avatar, Button, PageHeader, Skeleton, Table, TBody, TD, TH, THead, TR } from '../../components/ui';
import { useEntity } from '../entities/EntityProvider';
import { useI18n } from '../../i18n/I18nProvider';

export function DirectoryPage() {
  const { entityId } = useEntity();
  const { t } = useI18n();
  const navigate = useNavigate();

  const employees = useEmployeesListInfinite(
    { limit: 20, legal_entity_id: entityId ?? undefined },
    {
      query: {
        enabled: entityId !== null,
        initialPageParam: undefined,
        getNextPageParam: (lastPage: CursorPageEmployeeRead) => lastPage.next_cursor ?? undefined,
      },
    },
  );

  if (employees.isPending) {
    return (
      <>
        <PageHeader title={t('directory_title')} />
        <Skeleton className="h-64 w-full" />
      </>
    );
  }
  if (employees.isError) {
    return (
      <>
        <PageHeader title={t('directory_title')} />
        <p role="alert">Could not load employees.</p>
      </>
    );
  }

  const items: EmployeeRead[] = employees.data.pages.flatMap((page) => page.items);

  return (
    <>
      <PageHeader title={t('directory_title')} />
      <div className="overflow-x-auto rounded-lg border border-border bg-surface">
        <Table>
          <THead>
            <TR>
              <TH>Name</TH>
              <TH>{t('label_department')}</TH>
              <TH>Designation</TH>
              <TH>{t('label_nationality')}</TH>
            </TR>
          </THead>
          <TBody>
            {items.map((emp) => (
              <TR
                key={emp.id}
                className="cursor-pointer hover:bg-surface-2"
                onClick={() => navigate(`/people/${emp.id}`)}
              >
                <TD>
                  <div className="flex items-center gap-3">
                    <Avatar name={`${emp.first_name} ${emp.last_name}`} />
                    <span className="font-medium text-fg">
                      {emp.first_name} {emp.last_name}
                    </span>
                  </div>
                </TD>
                <TD>{emp.department || '—'}</TD>
                <TD>{emp.designation || '—'}</TD>
                <TD>{emp.nationality}</TD>
              </TR>
            ))}
          </TBody>
        </Table>
      </div>
      {employees.hasNextPage ? (
        <Button
          variant="secondary"
          size="sm"
          className="mt-3"
          onClick={() => void employees.fetchNextPage()}
          isLoading={employees.isFetchingNextPage}
        >
          Load more
        </Button>
      ) : null}
    </>
  );
}
