import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { setupServer } from 'msw/node';
import { MemoryRouter } from 'react-router-dom';
import { afterAll, afterEach, beforeAll, beforeEach, expect, test } from 'vitest';

import '../../api/client';
import { I18nProvider } from '../../i18n/I18nProvider';
import { EntityProvider } from '../entities/EntityProvider';
import { CompliancePage } from './CompliancePage';

const API = 'http://localhost:8000';
const ENTITY_ID = '33333333-0000-0000-0000-000000000000';

const server = setupServer();
beforeAll(() => server.listen({ onUnhandledRequest: 'error' }));
afterEach(() => server.resetHandlers());
afterAll(() => server.close());
beforeEach(() => window.localStorage.clear());

function dashboard(docs: Array<{ days: number; name: string }>) {
  return {
    legal_entity_id: ENTITY_ID,
    entity_name: 'Acme Trading LLC',
    jurisdiction: 'mainland_mohre',
    headcount: 3,
    payrun_gross_fils: '0',
    payrun_badge: 'SIF ready',
    expiring_count: docs.length,
    fourth_metric: 'emiratisation',
    fourth_metric_label: 'Emiratisation',
    fourth_metric_value: '0%',
    fourth_metric_sublabel: '',
    fourth_metric_progress: 0,
    expiring_documents: docs.map((d, i) => ({
      employee_id: `e${i}`,
      employee_name: d.name,
      document_type: 'visa',
      expiry_date: '2027-01-01',
      days_remaining: d.days,
    })),
    eos_rows: [],
  };
}

function renderCompliance(docs: Array<{ days: number; name: string }>) {
  server.use(
    http.get(`${API}/api/v1/legal-entities`, () =>
      HttpResponse.json({
        items: [
          {
            id: ENTITY_ID,
            company_id: 'c',
            name: 'Acme Trading LLC',
            jurisdiction: 'mainland_mohre',
            trade_license_no: '',
            created_at: new Date().toISOString(),
          },
        ],
        next_cursor: null,
      }),
    ),
    http.get(`${API}/api/v1/legal-entities/${ENTITY_ID}/dashboard`, () =>
      HttpResponse.json(dashboard(docs)),
    ),
  );
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <I18nProvider>
          <EntityProvider>
            <CompliancePage />
          </EntityProvider>
        </I18nProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

test('groups expiring documents into severity buckets', async () => {
  renderCompliance([
    { days: -3, name: 'Expired Person' },
    { days: 10, name: 'Critical Person' },
    { days: 25, name: 'Warning Person' },
    { days: 55, name: 'Upcoming Person' },
  ]);
  expect(await screen.findByText('Expired Person')).toBeInTheDocument();
  expect(screen.getByText('Critical Person')).toBeInTheDocument();
  expect(screen.getByText('Warning Person')).toBeInTheDocument();
  expect(screen.getByText('Upcoming Person')).toBeInTheDocument();
  expect(screen.getByText('3d overdue')).toBeInTheDocument();
});

test('shows all-clear when nothing expiring', async () => {
  renderCompliance([]);
  expect(await screen.findByText(/all documents are current/i)).toBeInTheDocument();
});
