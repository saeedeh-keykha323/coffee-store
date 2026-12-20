import axios, { type InternalAxiosRequestConfig } from 'axios';

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1/',
  withCredentials: true,
  withXSRFToken: true,
  xsrfCookieName: 'csrftoken',
  xsrfHeaderName: 'X-CSRFToken',
  headers: { 'Content-Type': 'application/json' },
});

let accessToken: string | null = null;
let refreshPromise: Promise<string | null> | null = null;
let authExpiredHandler: (() => void) | null = null;
let authEpoch = 0;
let logoutInProgress = false;

type RetryableRequest = InternalAxiosRequestConfig & { _retry?: boolean };

export function setAccessToken(token: string | null) {
  authEpoch += 1;
  accessToken = token;
  if (token) logoutInProgress = false;
}

export function getAccessToken() {
  return accessToken;
}

export function setAuthExpiredHandler(handler: (() => void) | null) {
  authExpiredHandler = handler;
}

export async function prepareCsrf() {
  await api.get('auth/csrf/');
}

/** One shared refresh promise for initial restoration and every Axios 401. */
export function refreshAccessToken(): Promise<string | null> {
  if (logoutInProgress) return Promise.resolve(null);
  if (refreshPromise) return refreshPromise;

  const requestEpoch = authEpoch;
  refreshPromise = prepareCsrf()
    .then(() => api.post('auth/refresh/'))
    .then((response) => {
      if (requestEpoch !== authEpoch) return null;
      const token = response.data.access as string;
      setAccessToken(token);
      return token;
    })
    .catch(() => {
      if (requestEpoch === authEpoch && !logoutInProgress) {
        authEpoch += 1;
        accessToken = null;
        authExpiredHandler?.();
      }
      return null;
    })
    .finally(() => {
      refreshPromise = null;
    });
  return refreshPromise;
}

/** Wait for an in-flight rotation, then revoke the current cookie token. */
export async function logoutSession() {
  logoutInProgress = true;
  try {
    if (refreshPromise) await refreshPromise;
    await prepareCsrf();
    const token = accessToken;
    await api.post('auth/logout/', {}, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
  } finally {
    authEpoch += 1;
    accessToken = null;
    refreshPromise = null;
    logoutInProgress = false;
  }
}

api.interceptors.request.use((config) => {
  if (accessToken) config.headers.Authorization = `Bearer ${accessToken}`;
  return config;
});

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error.config as RetryableRequest | undefined;
    if (
      error.response?.status === 401 &&
      original &&
      !original._retry &&
      !logoutInProgress &&
      !String(original.url || '').includes('auth/login') &&
      !String(original.url || '').includes('auth/register') &&
      !String(original.url || '').includes('auth/otp/') &&
      !String(original.url || '').includes('auth/password-recovery') &&
      !String(original.url || '').includes('auth/refresh') &&
      !String(original.url || '').includes('auth/logout')
    ) {
      original._retry = true;
      const token = await refreshAccessToken();
      if (token) {
        original.headers.Authorization = `Bearer ${token}`;
        return api(original);
      }
    }
    return Promise.reject(error);
  },
);
