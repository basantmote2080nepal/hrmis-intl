/**
 * The core product flow: log in as the demo tenant admin, switch the active legal
 * entity and watch the dashboard reshape by jurisdiction, then flip language (RTL)
 * and theme. Requires the demo seed: `task seed:hrmis` (admin@demo.meridianhr.ae).
 */
import { expect, test, type Page } from '@playwright/test';

const EMAIL = 'admin@demo.meridianhr.ae';
const PASSWORD = 'Demo-Passw0rd!';

async function selectEntity(page: Page, name: RegExp) {
  await page.getByRole('button', { name: /switch legal entity/i }).click();
  await page.getByRole('menuitem', { name }).click();
}

test('entity switch reshapes the dashboard by jurisdiction', async ({ page }) => {
  await page.goto('/login');
  await page.getByLabel(/email/i).fill(EMAIL);
  await page.getByLabel(/password/i).fill(PASSWORD);
  await page.getByRole('button', { name: /^log in$/i }).click();

  // Mainland entity → WPS/SIF + Emiratisation.
  await selectEntity(page, /Acme Trading LLC/i);
  await expect(page.getByText('SIF ready')).toBeVisible();
  await expect(page.getByText('Emiratisation')).toBeVisible();

  // DIFC entity → bank transfer + DEWS funding (same component, reshaped).
  await selectEntity(page, /Acme Capital DIFC/i);
  await expect(page.getByText('Bank transfer')).toBeVisible();
  await expect(page.getByText('DEWS funding')).toBeVisible();
  await expect(page.getByText('SIF ready')).toHaveCount(0);
});

test('language and theme toggles flip RTL and dark mode', async ({ page }) => {
  await page.goto('/login');
  await page.getByLabel(/email/i).fill(EMAIL);
  await page.getByLabel(/password/i).fill(PASSWORD);
  await page.getByRole('button', { name: /^log in$/i }).click();
  await expect(page.getByRole('button', { name: /switch legal entity/i })).toBeVisible();

  await page.getByRole('button', { name: /toggle language/i }).click();
  await expect(page.locator('html')).toHaveAttribute('dir', 'rtl');

  await page.getByRole('button', { name: /switch to dark theme/i }).click();
  await expect(page.locator('html')).toHaveClass(/dark/);
});
