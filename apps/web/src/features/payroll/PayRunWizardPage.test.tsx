import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { setupServer } from 'msw/node';
import { MemoryRouter } from 'react-router-dom';
import { afterAll, afterEach, beforeAll, beforeEach, expect, test } from 'vitest';

import '../../api/client';
import { I18nProvider } from '../../i18n/I18nProvider';
import { EntityProvider } from '../entities/EntityProvider';
import { PayRunWizardPage } from './PayRunWizardPage';

const API = 'http://localhost:8000';
const ENTITY_ID = '22222222-0000-0000-0000-000000000000';

const server = setupServer(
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
  http.get(`${API}/api/v1/legal-entities/${ENTITY_ID}/policies`, () =>
    HttpResponse.json({
      jurisdiction: 'mainland_mohre',
      pay_channel: 'wps_sif',
      payrun_badge: 'SIF ready',
      fourth_metric: 'emiratisation',
      eos_scheme: 'eosb',
      wizard_generate_label: 'Generate SIF (WPS file)',
    }),
  ),
  http.get(`${API}/api/v1/employees`, () =>
    HttpResponse.json({
      items: [
        {
          id: 'e1',
          legal_entity_id: ENTITY_ID,
          employee_no: 'E-1',
          first_name: 'Rita',
          last_name: 'Shrestha',
          email: '',
          nationality: 'NP',
          designation: 'Technician',
          department: 'Operations',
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
          basic_salary_fils: '1000000',
          allowances_fils: '200000',
        },
      ],
      next_cursor: null,
    }),
  ),
);

beforeAll(() => server.listen({ onUnhandledRequest: 'error' }));
afterEach(() => server.resetHandlers());
afterAll(() => server.close());
beforeEach(() => window.localStorage.clear());

function renderWizard() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <I18nProvider>
          <EntityProvider>
            <PayRunWizardPage />
          </EntityProvider>
        </I18nProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

test('wizard walks draft → review → generate (WPS label) → confirmation', async () => {
  renderWizard();
  const user = userEvent.setup();

  await user.click(await screen.findByRole('button', { name: /start review/i }));
  await user.click(await screen.findByRole('button', { name: /continue/i }));

  // Step-3 label is the jurisdiction's generate label from the policies resolver.
  const generate = await screen.findByRole('button', { name: 'Generate SIF (WPS file)' });
  await user.click(generate);

  // ~900ms busy state then auto-advance to confirmation.
  expect(await screen.findByText(/confirmed/i, undefined, { timeout: 2000 })).toBeInTheDocument();
  expect(screen.getByRole('button', { name: /mark pay run complete/i })).toBeInTheDocument();
});
