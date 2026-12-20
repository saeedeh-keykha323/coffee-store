import { api, prepareCsrf } from './client';
export const manage = {
  get: (path: string, params?: Record<string,string|number>) => api.get(`manage/${path}`, {params}),
  post: (path: string, data: unknown) => api.post(`manage/${path}`, data, data instanceof FormData ? {headers:{'Content-Type':undefined}} : undefined),
  delete: (path: string) => api.delete(`manage/${path}`),
  patch: (path: string, data: unknown) => api.patch(`manage/${path}`, data, data instanceof FormData ? {headers:{'Content-Type':undefined}} : undefined),
  staffLogin: async (email: string, password: string) => { await prepareCsrf(); return api.post('auth/staff-login/', {email,password}); },
};
