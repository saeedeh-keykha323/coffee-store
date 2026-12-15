import { api } from './client';

export const shippingApi = {
  contact: () => api.get('store/contact/'),
};
