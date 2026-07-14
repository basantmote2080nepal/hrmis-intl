/**
 * Web API wiring. Access token lives in memory ONLY; the refresh token is an
 * HttpOnly SameSite=Strict cookie the browser attaches automatically
 * (withCredentials). A response interceptor performs a single-flight refresh
 * on 401 and retries the original request once.
 */
import { AXIOS_INSTANCE, setApiConfig } from '@app/contracts';
import type { AxiosError, InternalAxiosRequestConfig } from 'axios';

let accessToken: string | null = null;
let onSessionExpired: (() => void) | null = null;

export function setAccessToken(token: string | null): void {
  accessToken = token;
}

export function getAccessToken(): string | null {
  return accessToken;
}

/** AuthProvider registers the "kick to /login" behavior here. */
export function setOnSessionExpired(handler: (() => void) | null): void {
  onSessionExpired = handler;
}

const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000';

setApiConfig({
  baseURL: API_URL,
  getAccessToken: () => accessToken,
  withCredentials: true,
});

// ── Single-flight refresh on 401 ──────────────────────────────────
let refreshInFlight: Promise<string> | null = null;

async function refreshAccessToken(): Promise<string> {
  refreshInFlight ??= AXIOS_INSTANCE.post<{ access_token: string }>('/api/v1/auth/refresh', {
    client: 'web',
  })
    .then((resp) => {
      const token = resp.data.access_token;
      setAccessToken(token);
      return token;
    })
    .finally(() => {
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
        onSessionExpired?.();
      }
    }
    throw error;
  },
);
