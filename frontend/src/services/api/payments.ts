import { api } from './client';

export const paymentsApi = {
  initiate: (order_number: string, idempotencyKey: string) => api.post(
    'payments/initiate/', { order_number }, { headers: { 'Idempotency-Key': idempotencyKey } },
  ),
  completeDevelopment: (attempt_id: number, outcome: 'success' | 'failure' | 'unknown') =>
    api.post('payments/dev-complete/', { attempt_id, outcome }),
};
