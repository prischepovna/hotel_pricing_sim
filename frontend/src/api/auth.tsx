import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import type { ReactNode } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { api, refreshSession, setAccessToken, setAuthLostHandler } from './client';
import type { RoleCode, TokenOut, UserOut } from './types';

export type AuthStatus = 'loading' | 'authenticated' | 'anonymous';

interface AuthContextValue {
  user: UserOut | null;
  status: AuthStatus;
  login: (login: string, password: string) => Promise<UserOut>;
  logout: () => Promise<void>;
  setUser: (user: UserOut) => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export const ROLE_HOME: Record<RoleCode, string> = {
  student: '/student/scenarios',
  teacher: '/teacher/users',
  analyst: '/analyst/datasets',
};

export const ROLE_LABEL: Record<RoleCode, string> = {
  student: 'Ученик',
  teacher: 'Преподаватель',
  analyst: 'Аналитик',
};

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [user, setUserState] = useState<UserOut | null>(null);
  const [status, setStatus] = useState<AuthStatus>('loading');

  const drop = useCallback(() => {
    setAccessToken(null);
    setUserState(null);
    setStatus('anonymous');
    queryClient.clear();
  }, [queryClient]);

  useEffect(() => {
    setAuthLostHandler(drop);
    let active = true;
    void refreshSession().then((token) => {
      if (!active) return;
      if (token) {
        setUserState(token.user);
        setStatus('authenticated');
      } else {
        setStatus('anonymous');
      }
    });
    return () => {
      active = false;
      setAuthLostHandler(null);
    };
  }, [drop]);

  const login = useCallback(async (loginName: string, password: string) => {
    const token = await api.post<TokenOut>('/auth/login', { login: loginName, password });
    setAccessToken(token.access_token);
    setUserState(token.user);
    setStatus('authenticated');
    return token.user;
  }, []);

  const logout = useCallback(async () => {
    try {
      await api.post('/auth/logout');
    } catch {
      // сессия на сервере могла уже истечь — локально выходим в любом случае
    }
    drop();
  }, [drop]);

  const setUser = useCallback((next: UserOut) => setUserState(next), []);

  const value = useMemo(
    () => ({ user, status, login, logout, setUser }),
    [user, status, login, logout, setUser],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth должен вызываться внутри AuthProvider');
  return ctx;
}
