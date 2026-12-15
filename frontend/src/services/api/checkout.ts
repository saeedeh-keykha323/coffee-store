import { api } from './client';

export const checkoutApi = {
  summary: () => api.get('checkout/summary/'),
  create: (payload: {
    address_id: string;
    cart_fingerprint: string;
    confirm_price_changes: boolean;
    confirmed_prices: Record<string, number>;
  }, idempotencyKey: string) => api.post('checkout/', payload, {
    headers: { 'Idempotency-Key': idempotencyKey },
  }),
};
