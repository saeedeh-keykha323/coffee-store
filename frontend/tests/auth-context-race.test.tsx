import React from 'react';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const mocks = vi.hoisted(() => ({
  refreshAccessToken: vi.fn(),
  setAccessToken: vi.fn(),
  setAuthExpiredHandler: vi.fn(),
  login: vi.fn(),
  me: vi.fn(),
  logout: vi.fn(),
}));

vi.mock('../src/services/api', () => ({
  authApi: {
    login: mocks.login,
    me: mocks.me,
    logout: mocks.logout,
  },
}));

vi.mock('../src/services/api/client', () => ({
  refreshAccessToken: mocks.refreshAccessToken,
  setAccessToken: mocks.setAccessToken,
  setAuthExpiredHandler: mocks.setAuthExpiredHandler,
}));

import { AuthProvider, useAuth } from '../src/context/AuthContext';

function Consumer() {
  const { user, logout } = useAuth();
  return <><span>{user ? user.mobile : 'signed-out'}</span><button onClick={() => void logout()}>logout</button></>;
}

describe('AuthProvider request generation', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.logout.mockResolvedValue(undefined);
  });

  it('does not restore stale authenticated state when logout races initial refresh', async () => {
    let resolveRefresh!: (value: string | null) => void;
    const refresh = new Promise<string | null>((resolve) => { resolveRefresh = resolve; });
    mocks.refreshAccessToken.mockReturnValue(refresh);

    render(<React.StrictMode><AuthProvider><Consumer /></AuthProvider></React.StrictMode>);
    fireEvent.click(screen.getByRole('button', { name: 'logout' }));
    await waitFor(() => expect(mocks.logout).toHaveBeenCalledTimes(1));

    await act(async () => { resolveRefresh('late-access-token'); });
    expect(mocks.me).not.toHaveBeenCalled();
    expect(screen.getByText('signed-out')).toBeTruthy();
  });
});
