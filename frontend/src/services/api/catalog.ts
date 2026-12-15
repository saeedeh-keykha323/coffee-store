import { api } from './client';

export const catalogApi = {
  products: (params?: Record<string, string | number>) => api.get('products/', { params }),
  product: (slug: string) => api.get(`products/${encodeURIComponent(slug)}/`),
  categories: () => api.get('categories/'),
  category: (slug: string) => api.get(`categories/${encodeURIComponent(slug)}/`),
};
