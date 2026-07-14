/**
 * Axios mutator used by every generated endpoint. Apps configure it once at
 * startup via setApiConfig() — web sets withCredentials (cookie refresh flow),
 * mobile wires secure-store tokens. See apps/web/src/api/client.ts and
 * apps/mobile/src/lib/api.ts.
 */
import Axios, { type AxiosError, type AxiosInstance, type AxiosRequestConfig } from 'axios';

export interface ApiConfig {
  baseURL: string;
  /** Return the current in-memory access token (or null before login). */
  getAccessToken?: () => string | null;
  /** Called on a 401 that the app-level interceptor did not recover. */
  onAuthError?: (error: AxiosError) => void;
  /** Web: true (send the HttpOnly refresh cookie). Mobile: false. */
  withCredentials?: boolean;
}

export const AXIOS_INSTANCE: AxiosInstance = Axios.create();

let apiConfig: ApiConfig = { baseURL: 'http://localhost:8000' };

export function setApiConfig(config: ApiConfig): void {
  apiConfig = config;
  AXIOS_INSTANCE.defaults.baseURL = config.baseURL;
  AXIOS_INSTANCE.defaults.withCredentials = config.withCredentials ?? false;
}

export function getApiConfig(): ApiConfig {
  return apiConfig;
}

AXIOS_INSTANCE.interceptors.request.use((request) => {
  const token = apiConfig.getAccessToken?.();
  if (token) {
    request.headers.Authorization = `Bearer ${token}`;
  }
  return request;
});

export const customInstance = <T>(
  config: AxiosRequestConfig,
  options?: AxiosRequestConfig,
): Promise<T> => {
  const source = Axios.CancelToken.source();
  const promise = AXIOS_INSTANCE({
    ...config,
    ...options,
    cancelToken: source.token,
  }).then(({ data }) => data as T);

  // @ts-expect-error — orval's cancellation contract attaches .cancel to the promise
  promise.cancel = () => source.cancel('Query was cancelled');

  return promise;
};

export type ErrorType<TError> = AxiosError<TError>;
export type BodyType<TBody> = TBody;
