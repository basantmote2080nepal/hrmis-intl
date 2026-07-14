/**
 * Full walking-skeleton flow: register → login → profile → sessions →
 * revoke another session → logout. Runs against the real API + Postgres.
 */
import { expect, test } from '@playwright/test';

const API_URL = 'http://localhost:8020';

test('register, login, view profile and sessions, revoke, logout', async ({ page }) => {
  const email = `e2e-${Date.now()}@example.com`;
  const password = 'e2e-password-123';

  // Register through the UI
  await page.goto('/register');
  await page.getByLabel(/email/i).fill(email);
  await page.getByLabel(/password/i).fill(password);
  await page.getByRole('button', { name: /create account/i }).click();
  await expect(page).toHaveURL(/\/login/);

  // Create a SECOND session directly against the API (a "phone" login)
  const apiLogin = await page.request.post(`${API_URL}/api/v1/auth/login`, {
    data: { email, password, client: 'mobile' },
  });
  expect(apiLogin.ok()).toBeTruthy();

  // Login through the UI
  await page.getByLabel(/email/i).fill(email);
  await page.getByLabel(/password/i).fill(password);
  await page.getByRole('button', { name: /^log in$/i }).click();
  await expect(page.getByTestId('me-email')).toHaveText(email);

  // Home renders the signed-in welcome
  await page.getByLabel('primary').getByRole('link', { name: /home/i }).click();
  await expect(page.getByRole('heading', { name: /welcome/i })).toBeVisible();

  // Sessions list shows both sessions, current one marked
  await page.getByRole('link', { name: /sessions/i }).click();
  await expect(page.getByTestId('session-row')).toHaveCount(2);
  await expect(page.getByText('(this device)')).toBeVisible();

  // Revoke the other session — optimistic UI drops it immediately
  await page.getByRole('button', { name: /revoke session/i }).click();
  await expect(page.getByTestId('session-row')).toHaveCount(1);

  // Logout returns to the login screen; protected routes bounce
  await page.getByRole('button', { name: /log out/i }).click();
  await page.goto('/me');
  await expect(page).toHaveURL(/\/login/);
});
