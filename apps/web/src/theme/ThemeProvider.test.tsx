import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, expect, test } from 'vitest';

import { ThemeProvider, useTheme } from './ThemeProvider';

beforeEach(() => {
  window.localStorage.clear();
  document.documentElement.classList.remove('dark');
});

function Probe() {
  const { theme, toggleTheme } = useTheme();
  return (
    <div>
      <span>theme:{theme}</span>
      <button onClick={toggleTheme}>toggle</button>
    </div>
  );
}

test('toggling theme adds the dark class on the root element', async () => {
  render(
    <ThemeProvider>
      <Probe />
    </ThemeProvider>,
  );
  expect(document.documentElement.classList.contains('dark')).toBe(false);

  await userEvent.setup().click(screen.getByRole('button', { name: 'toggle' }));

  expect(document.documentElement.classList.contains('dark')).toBe(true);
  expect(screen.getByText('theme:dark')).toBeInTheDocument();
});
