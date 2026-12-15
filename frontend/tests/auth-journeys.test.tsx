import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';

const authMocks = vi.hoisted(() => ({
  login: vi.fn(),
  acceptAccessToken: vi.fn(),
}));
const apiMocks = vi.hoisted(() => ({
  get: vi.fn(),
  post: vi.fn(),
  patch: vi.fn(),
  delete: vi.fn(),
  register: vi.fn(),
  verify: vi.fn(),
}));

vi.mock('../src/context/AuthContext', () => ({
  useAuth: () => authMocks,
}));
vi.mock('../src/services/api', () => ({
  api: apiMocks,
  authApi: {
    register: apiMocks.register,
    verify: apiMocks.verify,
  },
}));

import { LoginPage, RegisterPage, VerifyPhonePage } from '../src/pages/Pages';

beforeEach(() => {
  vi.clearAllMocks();
  sessionStorage.clear();
  authMocks.login.mockResolvedValue(undefined);
  authMocks.acceptAccessToken.mockResolvedValue(undefined);
});

describe('customer authentication journeys', () => {
  it('logs in with mobile and password without an OTP step', async () => {
    render(
      <MemoryRouter initialEntries={['/login']}>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/account" element={<p>ACCOUNT_PAGE</p>} />
        </Routes>
      </MemoryRouter>,
    );

    fireEvent.change(screen.getByLabelText('شماره موبایل'), { target: { value: '09121234567' } });
    fireEvent.change(screen.getByLabelText('رمز عبور'), { target: { value: 'StrongPass!234' } });
    fireEvent.click(screen.getByRole('button', { name: 'ورود' }));

    await screen.findByText('ACCOUNT_PAGE');
    expect(authMocks.login).toHaveBeenCalledWith('09121234567', 'StrongPass!234');
  });

  it('registers, verifies the OTP, and activates the customer session', async () => {
    apiMocks.register.mockResolvedValue({ data: { challenge_id: 17, development_otp: '123456' } });
    apiMocks.verify.mockResolvedValue({ data: { access: 'access-token' } });

    render(
      <MemoryRouter initialEntries={['/register']}>
        <Routes>
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/verify-phone" element={<VerifyPhonePage />} />
          <Route path="/account" element={<p>ACCOUNT_PAGE</p>} />
        </Routes>
      </MemoryRouter>,
    );

    fireEvent.change(screen.getByLabelText('شماره موبایل'), { target: { value: '09121234567' } });
    fireEvent.change(screen.getByLabelText('رمز عبور (حداقل ۱۰ کاراکتر)'), { target: { value: 'StrongPass!234' } });
    fireEvent.click(screen.getByRole('button', { name: 'دریافت کد تأیید' }));

    await screen.findByRole('heading', { name: 'تأیید شماره موبایل' });
    expect(screen.getByLabelText('کد تأیید ۶ رقمی')).toHaveValue('123456');
    fireEvent.click(screen.getByRole('button', { name: 'تأیید و فعال‌سازی' }));

    await screen.findByText('ACCOUNT_PAGE');
    expect(apiMocks.register).toHaveBeenCalledWith({ mobile: '09121234567', password: 'StrongPass!234' });
    expect(apiMocks.verify).toHaveBeenCalledWith({ challenge_id: 17, code: '123456' });
    expect(authMocks.acceptAccessToken).toHaveBeenCalledWith('access-token');
    expect(sessionStorage.getItem('otpChallenge')).toBeNull();
    expect(sessionStorage.getItem('devOtp')).toBeNull();
  });
});
