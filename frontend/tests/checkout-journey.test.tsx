import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';

const apiMocks = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn() }));
vi.mock('../src/services/api/client', () => ({
  api: apiMocks,
}));
vi.mock('../src/context/AuthContext', () => ({ useAuth: () => ({}) }));

import { CheckoutPage, OrderDetailPage, PaymentResultPage } from '../src/pages/Pages';

beforeEach(() => {
  vi.clearAllMocks();
  sessionStorage.clear();
  vi.stubGlobal('crypto', { randomUUID: vi.fn().mockReturnValueOnce('checkout-key').mockReturnValueOnce('payment-key').mockReturnValue('rotated-key') });
  apiMocks.get.mockImplementation((url: string) => Promise.resolve({
    data: url === 'addresses/'
      ? [{ public_id: 'address-uuid', recipient_name: 'Buyer', city: 'Tehran', full_address: 'Main Street' }]
      : {
          cart_fingerprint: 'a'.repeat(64),
          items: [{ sku: 'COF-250', product: 'Arabica', variant: '250g', quantity: 1, line_total_rial: 100000 }],
          subtotal_rial: 100000,
          shipping_configured: true,
          shipping_rial: 20000,
          total_rial: 120000,
          price_changes: [],
        },
  }));
  apiMocks.post.mockImplementation((url: string) => Promise.resolve({
    data: url === 'checkout/'
      ? { order_number: 'CF-ABC123' }
      : { status: 'reconciliation_required', redirect_url: null },
  }));
});

describe('checkout journey', () => {
  it('creates an order with a stable idempotency key and preserves an unknown payment hold', async () => {
    render(<MemoryRouter><CheckoutPage /></MemoryRouter>);

    await screen.findByRole('option', { name: /Buyer/ });
    fireEvent.change(screen.getByLabelText('آدرس ارسال'), { target: { value: 'address-uuid' } });
    fireEvent.click(screen.getByRole('button', { name: 'ثبت سفارش و پرداخت' }));

    await screen.findByText(/نتیجه شروع پرداخت قطعی نیست/);
    expect(apiMocks.post).toHaveBeenNthCalledWith(
      1,
      'checkout/',
      expect.objectContaining({ address_id: 'address-uuid', cart_fingerprint: 'a'.repeat(64) }),
      { headers: { 'Idempotency-Key': 'checkout-key' } },
    );
    expect(apiMocks.post).toHaveBeenNthCalledWith(
      2,
      'payments/initiate/',
      { order_number: 'CF-ABC123' },
      { headers: { 'Idempotency-Key': 'payment-key' } },
    );
    expect(sessionStorage.getItem('checkoutIdempotencyKey')).toBe('checkout-key');
    expect(sessionStorage.getItem('paymentIdempotencyKey')).toBe('payment-key');
  });

  it('does not trust a success query parameter while the server still reports pending payment', async () => {
    sessionStorage.setItem('pendingOrderNumber', 'CF-2026-000001');
    sessionStorage.setItem('checkoutIdempotencyKey', 'checkout-key');
    apiMocks.get.mockResolvedValue({ data: { order_number: 'CF-2026-000001', status: 'pending_payment' } });
    render(<MemoryRouter initialEntries={['/payment-result?status=success']}><PaymentResultPage /></MemoryRouter>);
    expect(await screen.findByText(/وضعیت سفارش: در انتظار پرداخت/)).toBeInTheDocument();
    expect(screen.queryByText('success')).not.toBeInTheDocument();
    expect(sessionStorage.getItem('pendingOrderNumber')).toBe('CF-2026-000001');
    expect(sessionStorage.getItem('checkoutIdempotencyKey')).toBe('checkout-key');
  });

  it('allows a fresh idempotent retry only after a terminal negative attempt', async () => {
    vi.stubGlobal('crypto', { randomUUID: vi.fn().mockReturnValue('retry-payment-key') });
    apiMocks.get.mockResolvedValue({ data: {
      order_number: 'CF-ABC123',
      status: 'pending_payment',
      payment_deadline: '2099-01-01T00:00:00+03:30',
      subtotal_rial: 100000,
      shipping_rial: 20000,
      total_rial: 120000,
      address_snapshot: { recipient_name: 'Buyer', recipient_mobile: '09121234567', province: 'Tehran', city: 'Tehran', full_address: 'Main Street', building_number: '1' },
      items: [{ sku: 'COF-250', product_name: 'Arabica', variant_title: '250g', quantity: 1, line_total_rial: 100000 }],
      payments: [{ status: 'failed', amount_rial: 120000, reference: 'failed-ref' }],
      shipment: null,
    } });
    apiMocks.post.mockResolvedValue({ data: { status: 'reconciliation_required', redirect_url: null } });

    render(
      <MemoryRouter initialEntries={['/orders/CF-ABC123']}>
        <Routes><Route path="/orders/:number" element={<OrderDetailPage />} /></Routes>
      </MemoryRouter>,
    );

    fireEvent.click(await screen.findByRole('button', { name: 'تلاش مجدد برای پرداخت' }));
    await screen.findByText(
      'نتیجه پرداخت نامشخص است و در حال بررسی خواهد بود.'
    );
    expect(apiMocks.post).toHaveBeenCalledWith(
      'payments/initiate/',
      { order_number: 'CF-ABC123' },
      { headers: { 'Idempotency-Key': 'retry-payment-key' } },
    );
  });

});
