/* The core product behaviour: ONE dashboard component reshapes entirely from the
   jurisdiction-driven payload — mainland vs DIFC — with no per-component branch. */
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { setupServer } from 'msw/node';
import { MemoryRouter } from 'react-router-dom';
import { afterAll, afterEach, beforeAll, beforeEach, expect, test } from 'vitest';

import '../../api/client';
import { I18nProvider } from '../../i18n/I18nProvider';
import { EntityProvider } from '../entities/EntityProvider';
import { DashboardPage } from './DashboardPage';

const API = 'http://localhost:8000';
const ENTITY_ID = '11111111-0000-0000-0000-000000000000';

const server = setupServer();
beforeAll(() => server.listen({ onUnhandledRequest: 'error' }));
afterEach(() => server.resetHandlers());
afterAll(() => server.close());
beforeEach(() => window.localStorage.clear());

function mainlandDashboard() {
  return {
    legal_entity_id: ENTITY_ID,
    entity_name: 'Acme Trading LLC',
    jurisdiction: 'mainland_mohre',
    headcount: 128,
    payrun_gross_fils: '84250000',
    payrun_badge: 'SIF ready',
    expiring_count: 14,
    fourth_metric: 'emiratisation',
    fourth_metric_label: 'Emiratisation',
    fourth_metric_value: '6.2%',
    fourth_metric_sublabel: 'target: 10%',
    fourth_metric_progress: 62,
    expiring_documents: [],
    eos_rows: [{ label: 'EOSB accrual (ledger)', value: 'AED 486,200' }],
  };
}

function difcDashboard() {
  return {
    ...mainlandDashboard(),
    entity_name: 'Acme Capital DIFC',
    jurisdiction: 'difc',
    payrun_badge: 'Bank transfer',
    fourth_metric: 'dews_funding',
    fourth_metric_label: 'DEWS funding',
    fourth_metric_value: '98.2%',
    fourth_metric_sublabel: 'Contributions current',
    eos_rows: [{ label: '5.83% tier (0–5 yrs)', value: 'AED 28,100' }],
  };
}

function renderDashboard(dashboard: ReturnType<typeof mainlandDashboard>) {
  server.use(
    http.get(`${API}/api/v1/legal-entities`, () =>
      HttpResponse.json({
        items: [
          {
            id: ENTITY_ID,
            company_id: 'c',
            name: dashboard.entity_name,
            jurisdiction: dashboard.jurisdiction,
            trade_license_no: '',
            created_at: new Date().toISOString(),
          },
        ],
        next_cursor: null,
      }),
    ),
    http.get(`${API}/api/v1/legal-entities/${ENTITY_ID}/dashboard`, () =>
      HttpResponse.json(dashboard),
    ),
  );
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <I18nProvider>
          <EntityProvider>
            <DashboardPage />
          </EntityProvider>
        </I18nProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

test('mainland entity shows WPS/emiratisation/EOSB', async () => {
  renderDashboard(mainlandDashboard());
  expect(await screen.findByText('SIF ready')).toBeInTheDocument();
  expect(screen.getByText('Emiratisation')).toBeInTheDocument();
  expect(screen.getByText('EOSB accrual (ledger)')).toBeInTheDocument();
  expect(screen.queryByText('DEWS funding')).not.toBeInTheDocument();
});

test('DIFC entity reshapes to bank transfer/DEWS', async () => {
  renderDashboard(difcDashboard());
  expect(await screen.findByText('Bank transfer')).toBeInTheDocument();
  expect(screen.getByText('DEWS funding')).toBeInTheDocument();
  expect(screen.getByText('5.83% tier (0–5 yrs)')).toBeInTheDocument();
  expect(screen.queryByText('SIF ready')).not.toBeInTheDocument();
});
