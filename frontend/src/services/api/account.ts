import { api } from './client';

export const accountApi = {
  profile: () => api.get('auth/me/'),
  updateProfile: (payload: { first_name?: string; last_name?: string; email?: string }) => api.patch('auth/me/', payload),
  addresses: () => api.get('addresses/'),
  createAddress: (payload: Record<string, unknown>) => api.post('addresses/', payload),
  updateAddress: (publicId: string, payload: Record<string, unknown>) => api.patch(`addresses/${publicId}/`, payload),
  deleteAddress: (publicId: string) => api.delete(`addresses/${publicId}/`),
};
