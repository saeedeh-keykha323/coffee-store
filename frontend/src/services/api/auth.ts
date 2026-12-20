import { api, logoutSession, prepareCsrf } from './client';

export const authApi = {
  login: async (data: { mobile: string; password: string }) => {
    await prepareCsrf();
    return api.post('auth/login/', data);
  },
  register: async (data: { mobile: string; password: string; first_name?: string; last_name?: string }) => {
    await prepareCsrf();
    return api.post('auth/register/', data);
  },
  verify: async (data: { challenge_id: number; code: string }) => {
    await prepareCsrf();
    return api.post('auth/otp/verify/', data);
  },
  resend: async (challenge_id: number) => {
    await prepareCsrf();
    return api.post('auth/otp/resend/', { challenge_id });
  },
  logout: () => logoutSession(),
  me: () => api.get('auth/me/'),
  recover: async (mobile: string) => {
    await prepareCsrf();
    return api.post('auth/password-recovery/', { mobile });
  },
  verifyRecovery: async (mobile: string, code: string) => {
    await prepareCsrf();
    return api.post('auth/password-recovery/verify/', { mobile, code });
  },
  completeRecovery: async (recovery_token: string, password: string) => {
    await prepareCsrf();
    return api.post('auth/password-recovery/complete/', { recovery_token, password });
  },
};
