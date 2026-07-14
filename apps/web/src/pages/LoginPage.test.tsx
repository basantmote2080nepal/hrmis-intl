/**
 * Reference component test: MSW intercepts the real generated client,
 * QueryClientProvider + MemoryRouter wrap, user-event drives the form.
 */
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { setupServer } from 'msw/node';
import type { ReactNode } from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterAll, afterEach, beforeAll, expect, test } from 'vitest';

import '../api/client';
import { AuthProvider } from '../auth/AuthProvider';
import { LoginPage } from './LoginPage';

const API = 'http://localhost:8000';

const server = setupServer(
  // AuthProvider bootstrap: no live session
  http.post(`${API}/api/v1/auth/refresh`, () =>
    HttpResponse.json({ detail: 'Missing refresh token' }, { status: 401 }),
  ),
);

beforeAll(() => server.listen({ onUnhandledRequest: 'error' }));
afterEach(() => server.resetHandlers());
afterAll(() => server.close());

function renderPage(children: ReactNode) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={['/login']}>
        <AuthProvider>{children}</AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

test('successful login stores the access token and fetches the profile', async () => {
  let sawAuthHeader = '';
  server.use(
    http.post(`${API}/api/v1/auth/login`, () =>
      HttpResponse.json({ access_token: 'jwt-abc', token_type: 'bearer', refresh_token: null }),
    ),
    http.get(`${API}/api/v1/users/me`, ({ request }) => {
      sawAuthHeader = request.headers.get('Authorization') ?? '';
      return HttpResponse.json({
        id: '4f5a12aa-0000-0000-0000-000000000000',
        email: 'user@example.com',
        is_active: true,
        created_at: new Date().toISOString(),
      });
    }),
  );

  renderPage(<LoginPage />);
  const user = userEvent.setup();
  await user.type(await screen.findByLabelText(/email/i), 'user@example.com');
  await user.type(screen.getByLabelText(/password/i), 'correct-horse-9');
  await user.click(screen.getByRole('button', { name: /log in/i }));

  await waitFor(() => expect(sawAuthHeader).toBe('Bearer jwt-abc'));
});

test('failed login shows an error and keeps the form usable', async () => {
  server.use(
    http.post(`${API}/api/v1/auth/login`, () =>
      HttpResponse.json({ detail: 'Invalid credentials' }, { status: 401 }),
    ),
  );

  renderPage(<LoginPage />);
  const user = userEvent.setup();
  await user.type(await screen.findByLabelText(/email/i), 'user@example.com');
  await user.type(screen.getByLabelText(/password/i), 'wrong-password');
  await user.click(screen.getByRole('button', { name: /log in/i }));

  expect(await screen.findByRole('alert')).toHaveTextContent(/invalid/i);
  expect(screen.getByRole('button', { name: /log in/i })).toBeEnabled();
});
