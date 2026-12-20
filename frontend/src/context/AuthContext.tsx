import { createContext, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { authApi } from '../services/api';
import { manage } from '../services/api/manage';
import { refreshAccessToken, setAccessToken, setAuthExpiredHandler } from '../services/api/client';

type User = { id: string; mobile: string; first_name: string; last_name: string; is_phone_verified: boolean; email?: string; is_staff: boolean; is_superuser: boolean; date_joined: string };
type AuthValue = {
  user: User | null;
  loading: boolean;
  login: (mobile: string, password: string) => Promise<void>;
  staffLogin: (email: string, password: string) => Promise<void>;
  acceptAccessToken: (token: string) => Promise<void>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
};
const AuthContext = createContext<AuthValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const authOperation = useRef(0);

  const refresh = async () => {
    const operation = ++authOperation.current;
    const token = await refreshAccessToken();
    if (operation !== authOperation.current) return;
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const me = await authApi.me();
      if (operation === authOperation.current) setUser(me.data);
    } catch {
      if (operation === authOperation.current) {
        setAccessToken(null);
        setUser(null);
      }
    } finally {
      if (operation === authOperation.current) setLoading(false);
    }
  };

  useEffect(() => {
    setAuthExpiredHandler(() => {
      authOperation.current += 1;
      setAccessToken(null);
      setUser(null);
      setLoading(false);
    });
    void refresh();
    return () => setAuthExpiredHandler(null);
  }, []);

  const login = async (mobile: string, password: string) => {
    const operation = ++authOperation.current;
    const response = await authApi.login({ mobile, password });
    if (operation !== authOperation.current) return;
    setAccessToken(response.data.access);
    const me = await authApi.me();
    if (operation === authOperation.current) setUser(me.data);
  };

  const staffLogin = async (email: string, password: string) => {
    const operation = ++authOperation.current;
    const response = await manage.staffLogin(email, password);
    if (operation !== authOperation.current) return;
    setAccessToken(response.data.access);
    const me = await authApi.me();
    if (operation === authOperation.current) setUser(me.data);
  };

  const acceptAccessToken = async (token: string) => {
    const operation = ++authOperation.current;
    setAccessToken(token);
    const me = await authApi.me();
    if (operation === authOperation.current) setUser(me.data);
  };

  const logout = async () => {
    const operation = ++authOperation.current;
    try {
      await authApi.logout();
    } finally {
      if (operation === authOperation.current) {
        setAccessToken(null);
        setUser(null);
        setLoading(false);
      }
    }
  };

  const value = useMemo(
    () => ({ user, loading, login, staffLogin, acceptAccessToken, logout, refresh }),
    [user, loading],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) throw new Error('useAuth must be used inside AuthProvider');
  return value;
}
