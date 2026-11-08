import { render } from '@testing-library/react';
import type { ReactElement } from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { vi } from 'vitest';
import { AuthProvider } from '../api/auth';
import { ToastProvider } from '../components/Toast';
import type { UserOut } from '../api/types';

export const jsonResponse = (body: unknown, status = 200): Response =>
  new Response(status === 204 ? null : JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });

export const apiError = (status: number, code: string, message: string, details: unknown = null): Response =>
  jsonResponse({ code, message, details, correlation_id: 'cid-test' }, status);

export const makeUser = (role: UserOut['role_code'], extra: Partial<UserOut> = {}): UserOut => ({
  id: 1,
  login: 'user1',
  full_name: 'Иван Тестов',
  email: null,
  status: 'active',
  role_code: role,
  group_id: null,
  ...extra,
});

export const tokenFor = (user: UserOut) => ({ access_token: 'tok-1', expires_in: 900, user });

/** Подменяет fetch и возвращает мок. */
export function stubFetch(handler: (url: string, init: RequestInit) => Response | Promise<Response>) {
  const mock = vi.fn((url: string, init: RequestInit = {}) => Promise.resolve(handler(url, init)));
  vi.stubGlobal('fetch', mock);
  return mock;
}

interface Options {
  route?: string;
  withAuth?: boolean;
}

export function renderWithProviders(ui: ReactElement, { route = '/', withAuth = false }: Options = {}) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  const tree = (
    <QueryClientProvider client={client}>
      <ToastProvider>
        <MemoryRouter initialEntries={[route]} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>{withAuth ? <AuthProvider>{ui}</AuthProvider> : ui}</MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>
  );
  return { client, ...render(tree) };
}
