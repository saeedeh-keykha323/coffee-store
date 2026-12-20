import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';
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

import {
  LoginPage,
  RegisterPage,
  VerifyPhonePage,
} from '../src/pages/Pages';

const labels = {
  mobile: '\u0634\u0645\u0627\u0631\u0647 \u0645\u0648\u0628\u0627\u06cc\u0644',
  password: '\u0631\u0645\u0632 \u0639\u0628\u0648\u0631',
  firstName: '\u0646\u0627\u0645',
  lastName: '\u0646\u0627\u0645 \u062e\u0627\u0646\u0648\u0627\u062f\u06af\u06cc',
  confirmPassword: '\u062a\u06a9\u0631\u0627\u0631 \u0631\u0645\u0632 \u0639\u0628\u0648\u0631',
  login: '\u0648\u0631\u0648\u062f',
};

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
          <Route
            path="/account"
            element={<p>ACCOUNT_PAGE</p>}
          />
        </Routes>
      </MemoryRouter>,
    );

    fireEvent.change(screen.getByLabelText(labels.mobile), {
      target: { value: '09121234567' },
    });

    fireEvent.change(screen.getByLabelText(labels.password), {
      target: { value: 'StrongPass!234' },
    });

    fireEvent.click(
      screen.getByRole('button', { name: labels.login }),
    );

    await screen.findByText('ACCOUNT_PAGE');

    expect(authMocks.login).toHaveBeenCalledTimes(1);
    expect(apiMocks.verify).not.toHaveBeenCalled();
  });

  it('registers, verifies the OTP, and activates the customer session', async () => {
    apiMocks.register.mockResolvedValue({
      data: {
        challenge_id: 17,
        development_otp: '123456',
      },
    });

    apiMocks.verify.mockResolvedValue({
      data: {
        access: 'access-token',
      },
    });

    render(
      <MemoryRouter initialEntries={['/register']}>
        <Routes>
          <Route path="/register" element={<RegisterPage />} />
          <Route
            path="/verify-phone"
            element={<VerifyPhonePage />}
          />
          <Route
            path="/account"
            element={<p>ACCOUNT_PAGE</p>}
          />
        </Routes>
      </MemoryRouter>,
    );

    fireEvent.change(
      screen.getByLabelText(labels.firstName, { exact: true }),
      { target: { value: 'Ali' } },
    );

    fireEvent.change(screen.getByLabelText(labels.lastName), {
      target: { value: 'Ahmadi' },
    });

    fireEvent.change(screen.getByLabelText(labels.mobile), {
      target: { value: '09121234567' },
    });

    fireEvent.change(
      screen.getByLabelText(/^\u0631\u0645\u0632 \u0639\u0628\u0648\u0631/),
      { target: { value: 'StrongPass!234' } },
    );

    fireEvent.change(
      screen.getByLabelText(labels.confirmPassword),
      { target: { value: 'StrongPass!234' } },
    );

    fireEvent.click(
      screen.getByRole('button', {
        name: 'دریافت کد تأیید',
      }),
    );

    await screen.findByRole('heading', {
      name: '\u062a\u0623\u06cc\u06cc\u062f \u0634\u0645\u0627\u0631\u0647 \u0645\u0648\u0628\u0627\u06cc\u0644',
    });

    expect(
      screen.getByLabelText(
        '\u06a9\u062f \u062a\u0623\u06cc\u06cc\u062f \u06f6 \u0631\u0642\u0645\u06cc',
      ),
    ).toHaveValue('123456');

    fireEvent.click(
      screen.getByRole('button', {
        name: '\u062a\u0623\u06cc\u06cc\u062f \u0648 \u0641\u0639\u0627\u0644\u200c\u0633\u0627\u0632\u06cc',
      }),
    );

    await screen.findByText('ACCOUNT_PAGE');

    expect(apiMocks.register).toHaveBeenCalledWith({
      mobile: '09121234567',
      password: 'StrongPass!234',
      first_name: 'Ali',
      last_name: 'Ahmadi',
    });

    expect(apiMocks.verify).toHaveBeenCalledWith({
      challenge_id: 17,
      code: '123456',
    });

    expect(authMocks.acceptAccessToken).toHaveBeenCalledWith(
      'access-token',
    );

    expect(sessionStorage.getItem('otpChallenge')).toBeNull();
    expect(sessionStorage.getItem('devOtp')).toBeNull();
  });
});