/**
 * Mobile API wiring. Refresh token lives in secure-store and is sent in the
 * request BODY (client: "mobile") — no cookies. Access token in memory.
 * 401s trigger a single-flight refresh + one retry, mirroring the web client.
 */
import { AXIOS_INSTANCE, setApiConfig } from '@app/contracts';
import type { AxiosError, InternalAxiosRequestConfig } from 'axios';

import { clearRefreshToken, loadRefreshToken, saveRefreshToken } from './auth-store';

let accessToken: string | null = null;
let onSessionExpired: (() => void) | null = null;

export function setAccessToken(token: string | null): void {
  accessToken = token;
}

export function setOnSessionExpired(handler: (() => void) | null): void {
  onSessionExpired = handler;
}

const API_URL = process.env.EXPO_PUBLIC_API_URL ?? 'http://localhost:8000';

setApiConfig({
  baseURL: API_URL,
  getAccessToken: () => accessToken,
  withCredentials: false,
});

let refreshInFlight: Promise<string> | null = null;

export async function refreshAccessToken(): Promise<string> {
  refreshInFlight ??= (async () => {
    const stored = await loadRefreshToken();
    if (!stored) {
      throw new Error('No refresh token stored');
    }
    const resp = await AXIOS_INSTANCE.post<{
      access_token: string;
      refresh_token: string | null;
    }>('/api/v1/auth/refresh', { refresh_token: stored, client: 'mobile' });
    const { access_token, refresh_token } = resp.data;
    if (refresh_token) {
      await saveRefreshToken(refresh_token); // rotation — persist the NEW token
    }
    setAccessToken(access_token);
    return access_token;
  })().finally(() => {
    refreshInFlight = null;
  });
  return refreshInFlight;
}

interface RetriableConfig extends InternalAxiosRequestConfig {
  _retried?: boolean;
}

AXIOS_INSTANCE.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const config = error.config as RetriableConfig | undefined;
    const url = config?.url ?? '';
    const isAuthPath = url.includes('/auth/login') || url.includes('/auth/refresh');

    if (error.response?.status === 401 && config && !config._retried && !isAuthPath) {
      config._retried = true;
      try {
        await refreshAccessToken();
        return await AXIOS_INSTANCE(config);
      } catch {
        setAccessToken(null);
        await clearRefreshToken();
        onSessionExpired?.();
      }
    }
    throw error;
  },
);
