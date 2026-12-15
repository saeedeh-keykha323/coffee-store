import { api } from './client';

export const cartApi = {
  get: () => api.get('cart/'),
  add: (variant_id: number, quantity: number) => api.post('cart/', { variant_id, quantity }),
  update: (item_id: number, quantity: number) => api.patch('cart/', { item_id, quantity }),
  remove: (item_id: number) => api.delete('cart/', { data: { item_id } }),
};
