import { beforeEach, describe, expect, it, vi } from 'vitest';

const axiosMocks = vi.hoisted(() => {
  const client: any = vi.fn();
  const requestUse = vi.fn();
  const responseUse = vi.fn();
  Object.assign(client, {
    get: vi.fn(),
    post: vi.fn(),
    interceptors: {
      request: { use: requestUse },
      response: { use: responseUse },
    },
  });
  return { client, create: vi.fn(() => client), requestUse, responseUse };
});

vi.mock('axios', () => ({ default: { create: axiosMocks.create } }));

import { api, authApi, setAccessToken } from '../src/services/api';
const requestInterceptor = axiosMocks.requestUse.mock.calls[0][0];
const responseErrorInterceptor = axiosMocks.responseUse.mock.calls[0][1];

beforeEach(() => {
  vi.clearAllMocks();
  setAccessToken(null);
});

describe('API client authentication behavior', () => {
  it('fetches a CSRF token before password login', async () => {
    axiosMocks.client.get.mockResolvedValue({ data: { csrfToken: 'csrf-value' } });
    axiosMocks.client.post.mockResolvedValue({ data: { access: 'access-value' } });

    await authApi.login({ mobile: '09121234567', password: 'StrongPass!234' });

    expect(axiosMocks.client.get).toHaveBeenCalledWith('auth/csrf/');
    expect(axiosMocks.client.post).toHaveBeenCalledWith('auth/login/', {
      mobile: '09121234567', password: 'StrongPass!234',
    });
  });

  it('attaches the in-memory access token without using persistent browser storage', () => {
    setAccessToken('short-lived-access-token');
    const config: any = { headers: {} };

    expect(requestInterceptor(config).headers.Authorization).toBe('Bearer short-lived-access-token');
    expect(sessionStorage.getItem('accessToken')).toBeNull();
  });

  it('shares one refresh request between concurrent 401 responses', async () => {
    axiosMocks.client.get.mockResolvedValue({ data: { csrfToken: 'csrf-value' } });
    axiosMocks.client.post.mockResolvedValue({ data: { access: 'rotated-access-token' } });
    axiosMocks.client.mockResolvedValue({ data: 'retried' });
    const first: any = { config: { url: 'orders/', headers: {} }, response: { status: 401 } };
    const second: any = { config: { url: 'cart/', headers: {} }, response: { status: 401 } };

    const results = await Promise.all([responseErrorInterceptor(first), responseErrorInterceptor(second)]);

    expect(axiosMocks.client.post).toHaveBeenCalledTimes(1);
    expect(axiosMocks.client.post).toHaveBeenCalledWith('auth/refresh/');
    expect(axiosMocks.client).toHaveBeenCalledTimes(2);
    expect(first.config.headers.Authorization).toBe('Bearer rotated-access-token');
    expect(second.config.headers.Authorization).toBe('Bearer rotated-access-token');
    expect(results).toHaveLength(2);
  });
});
