import * as LocalAuthentication from 'expo-local-authentication';

import {
  STALE_AFTER_MS,
  authenticateIfCapable,
  clearBackgrounded,
  gateOnForeground,
  isStale,
  markBackgrounded,
} from '../biometric';

const hasHardware = LocalAuthentication.hasHardwareAsync as jest.Mock;
const isEnrolled = LocalAuthentication.isEnrolledAsync as jest.Mock;
const authenticate = LocalAuthentication.authenticateAsync as jest.Mock;

beforeEach(() => {
  clearBackgrounded();
  jest.clearAllMocks();
});

test('skips silently when no biometric hardware (simulator degrade)', async () => {
  hasHardware.mockResolvedValue(false);
  expect(await authenticateIfCapable()).toBe(true);
  expect(authenticate).not.toHaveBeenCalled();
});

test('skips silently when hardware exists but nothing is enrolled', async () => {
  hasHardware.mockResolvedValue(true);
  isEnrolled.mockResolvedValue(false);
  expect(await authenticateIfCapable()).toBe(true);
  expect(authenticate).not.toHaveBeenCalled();
});

test('prompts and honors the result when capable', async () => {
  hasHardware.mockResolvedValue(true);
  isEnrolled.mockResolvedValue(true);
  authenticate.mockResolvedValue({ success: false });
  expect(await authenticateIfCapable()).toBe(false);
  expect(authenticate).toHaveBeenCalled();
});

test('staleness only after the 15-minute threshold', () => {
  const t0 = 1_000_000;
  markBackgrounded(t0);
  expect(isStale(t0 + STALE_AFTER_MS - 1)).toBe(false);
  expect(isStale(t0 + STALE_AFTER_MS + 1)).toBe(true);
});

test('foreground gate prompts only when stale', async () => {
  hasHardware.mockResolvedValue(true);
  isEnrolled.mockResolvedValue(true);
  authenticate.mockResolvedValue({ success: true });

  const t0 = Date.now() - STALE_AFTER_MS - 1000;
  markBackgrounded(t0);
  expect(await gateOnForeground()).toBe(true);
  expect(authenticate).toHaveBeenCalledTimes(1);

  // Short background stay — no prompt
  markBackgrounded();
  expect(await gateOnForeground()).toBe(true);
  expect(authenticate).toHaveBeenCalledTimes(1);
});
