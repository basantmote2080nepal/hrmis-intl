/**
 * Biometric re-auth gate: prompt when the app returns to the foreground after
 * more than STALE_AFTER_MS in the background. Gates the UI only — it never
 * revokes sessions. Degrades silently on devices/simulators without
 * hardware or enrolled biometrics.
 */
import * as LocalAuthentication from 'expo-local-authentication';

export const STALE_AFTER_MS = 15 * 60 * 1000;

let backgroundedAt: number | null = null;

export function markBackgrounded(now: number = Date.now()): void {
  backgroundedAt = now;
}

export function isStale(now: number = Date.now()): boolean {
  return backgroundedAt !== null && now - backgroundedAt > STALE_AFTER_MS;
}

export function clearBackgrounded(): void {
  backgroundedAt = null;
}

/**
 * Returns true when the user may proceed (authenticated OR no biometric
 * capability). Returns false only on an explicit failed/cancelled prompt.
 */
export async function authenticateIfCapable(): Promise<boolean> {
  const hasHardware = await LocalAuthentication.hasHardwareAsync();
  if (!hasHardware) {
    return true; // simulator / no sensor — skip silently
  }
  const enrolled = await LocalAuthentication.isEnrolledAsync();
  if (!enrolled) {
    return true; // no fingerprints/faces enrolled — skip silently
  }
  const result = await LocalAuthentication.authenticateAsync({
    promptMessage: 'Unlock',
    cancelLabel: 'Cancel',
  });
  return result.success;
}

/** Foreground-return handler: prompt only when the background stay was long. */
export async function gateOnForeground(): Promise<boolean> {
  if (!isStale()) {
    clearBackgrounded();
    return true;
  }
  clearBackgrounded();
  return authenticateIfCapable();
}
