import { api } from './client';

export const ordersApi = {
  list: (page = 1) => api.get('orders/', { params: { page } }),
  detail: (orderNumber: string) => api.get(`orders/${encodeURIComponent(orderNumber)}/`),
};
