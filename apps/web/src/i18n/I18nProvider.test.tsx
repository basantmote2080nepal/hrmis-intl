import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, expect, test } from 'vitest';

import { I18nProvider, useI18n } from './I18nProvider';

beforeEach(() => {
  window.localStorage.clear();
  document.documentElement.dir = 'ltr';
});

function Probe() {
  const { t, toggleLang } = useI18n();
  return (
    <div>
      <span>{t('nav_dashboard')}</span>
      <button onClick={toggleLang}>switch</button>
    </div>
  );
}

test('toggling language flips dir to rtl and translates chrome', async () => {
  render(
    <I18nProvider>
      <Probe />
    </I18nProvider>,
  );
  expect(document.documentElement.dir).toBe('ltr');
  expect(screen.getByText('Dashboard')).toBeInTheDocument();

  await userEvent.setup().click(screen.getByRole('button', { name: 'switch' }));

  expect(document.documentElement.dir).toBe('rtl');
  expect(screen.getByText('لوحة القيادة')).toBeInTheDocument();
});
