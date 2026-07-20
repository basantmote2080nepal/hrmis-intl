import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { setupServer } from 'msw/node';
import { MemoryRouter } from 'react-router-dom';
import { afterAll, afterEach, beforeAll, beforeEach, expect, test } from 'vitest';

import '../../api/client';
import { AuthProvider } from '../../auth/AuthProvider';
import { I18nProvider } from '../../i18n/I18nProvider';
import { EntityProvider } from '../entities/EntityProvider';
import { LeavePage } from './LeavePage';

const API = 'http://localhost:8000';
const ENTITY_ID = '44444444-0000-0000-0000-000000000000';
const EMP_ID = '55555555-0000-0000-0000-000000000000';

const server = setupServer();
beforeAll(() => server.listen({ onUnhandledRequest: 'error' }));
afterEach(() => server.resetHandlers());
afterAll(() => server.close());
beforeEach(() => window.localStorage.clear());

function baseHandlers(role: string) {
  return [
    http.post(`${API}/api/v1/auth/refresh`, () =>
      HttpResponse.json({ access_token: 'jwt', token_type: 'bearer', refresh_token: null }),
    ),
    http.get(`${API}/api/v1/users/me`, () =>
      HttpResponse.json({
        id: 'u1',
        email: 'hr@example.com',
        is_active: true,
        created_at: new Date().toISOString(),
        full_name: 'HR User',
        role,
        employee_id: null,
        tenant_id: 't1',
      }),
    ),
    http.get(`${API}/api/v1/legal-entities`, () =>
      HttpResponse.json({
        items: [
          {
            id: ENTITY_ID,
            company_id: 'c',
            name: 'Acme',
            jurisdiction: 'mainland_mohre',
            trade_license_no: '',
            created_at: new Date().toISOString(),
          },
        ],
        next_cursor: null,
      }),
    ),
    http.get(`${API}/api/v1/employees`, () =>
      HttpResponse.json({
        items: [
          {
            id: EMP_ID,
            legal_entity_id: ENTITY_ID,
            employee_no: 'E-1',
            first_name: 'Rita',
            last_name: 'Shrestha',
            email: '',
            nationality: 'NP',
            designation: '',
            department: '',
            manager_id: null,
            contract_type: 'unlimited',
            date_joined: '2022-01-01',
            date_of_birth: null,
            status: 'active',
            visa_expiry_date: null,
            emirates_id_expiry_date: null,
            labour_card_expiry_date: null,
            passport_expiry_date: null,
            created_at: new Date().toISOString(),
            basic_salary_fils: null,
            allowances_fils: null,
          },
        ],
        next_cursor: null,
      }),
    ),
    http.get(`${API}/api/v1/leave/types`, () =>
      HttpResponse.json({
        items: [
          { id: 'lt1', name: 'Annual Leave', days_per_year: 30, is_paid: true, created_at: new Date().toISOString() },
        ],
        next_cursor: null,
      }),
    ),
    http.get(`${API}/api/v1/leave/requests`, () =>
      HttpResponse.json({
        items: [
          {
            id: 'lr1',
            employee_id: EMP_ID,
            leave_type_id: 'lt1',
            start_date: '2026-08-01',
            end_date: '2026-08-05',
            days: 5,
            reason: 'Vacation',
            status: 'pending',
            decided_by: null,
            decided_at: null,
            created_at: new Date().toISOString(),
          },
        ],
        next_cursor: null,
      }),
    ),
  ];
}

function renderLeave() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <I18nProvider>
          <AuthProvider>
            <EntityProvider>
              <LeavePage />
            </EntityProvider>
          </AuthProvider>
        </I18nProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

test('hr manager sees the approve action on a pending request', async () => {
  server.use(...baseHandlers('hr_manager'));
  renderLeave();
  expect(await screen.findByText('Rita Shrestha')).toBeInTheDocument();
  expect(await screen.findByRole('button', { name: /approve/i })).toBeInTheDocument();
});

test('plain employee does not see the approve action', async () => {
  server.use(...baseHandlers('employee'));
  renderLeave();
  expect(await screen.findByText('Rita Shrestha')).toBeInTheDocument();
  await waitFor(() => expect(screen.queryByRole('button', { name: /approve/i })).toBeNull());
});
