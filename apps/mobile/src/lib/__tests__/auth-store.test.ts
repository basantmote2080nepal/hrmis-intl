import * as SecureStore from 'expo-secure-store';

import { clearRefreshToken, loadRefreshToken, saveRefreshToken } from '../auth-store';

test('round-trips the refresh token through secure-store', async () => {
  await saveRefreshToken('refresh-abc');
  expect(await loadRefreshToken()).toBe('refresh-abc');
  expect(SecureStore.setItemAsync).toHaveBeenCalledWith('auth.refresh_token', 'refresh-abc');
});

test('clear removes the stored token', async () => {
  await saveRefreshToken('refresh-abc');
  await clearRefreshToken();
  expect(await loadRefreshToken()).toBeNull();
});
