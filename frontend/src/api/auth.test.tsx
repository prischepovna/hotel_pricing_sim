import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Route, Routes, useLocation } from 'react-router-dom';
import { beforeEach, describe, expect, it } from 'vitest';
import { ProtectedRoute } from '../components/ProtectedRoute';
import { HomeRedirect } from '../components/ProtectedRoute';
import { apiError, jsonResponse, makeUser, renderWithProviders, stubFetch, tokenFor } from '../test/utils';
import { useAuth } from './auth';
import { getAccessToken, setAccessToken } from './client';
import type { RoleCode } from './types';

function Where() {
  return <div data-testid="where">{useLocation().pathname}</div>;
}

function Logout() {
  const { logout } = useAuth();
  return (
    <button type="button" onClick={() => void logout()}>
      выйти
    </button>
  );
}

function TestApp() {
  return (
    <>
      <Where />
      <Routes>
        <Route path="/" element={<HomeRedirect />} />
        <Route path="/login" element={<div>страница входа</div>} />
        <Route element={<ProtectedRoute roles={['student']} />}>
          <Route path="/student/scenarios" element={<div>рабочее место ученика</div>} />
        </Route>
        <Route element={<ProtectedRoute roles={['teacher']} />}>
          <Route path="/teacher/users" element={<div>рабочее место преподавателя</div>} />
          <Route path="/teacher/other" element={<Logout />} />
        </Route>
        <Route element={<ProtectedRoute roles={['analyst']} />}>
          <Route path="/analyst/datasets" element={<div>рабочее место аналитика</div>} />
        </Route>
      </Routes>
    </>
  );
}

const sessionFor = (role: RoleCode) =>
  stubFetch((url) => (url.endsWith('/auth/refresh') ? jsonResponse(tokenFor(makeUser(role))) : jsonResponse(null, 204)));

describe('AuthProvider и защищённые маршруты', () => {
  beforeEach(() => setAccessToken(null));

  it.each([
    ['student', 'рабочее место ученика', '/student/scenarios'],
    ['teacher', 'рабочее место преподавателя', '/teacher/users'],
    ['analyst', 'рабочее место аналитика', '/analyst/datasets'],
  ] as const)('восстанавливает сессию и с корня ведёт %s в его пространство', async (role, text, path) => {
    sessionFor(role);
    renderWithProviders(<TestApp />, { route: '/', withAuth: true });
    expect(await screen.findByText(text)).toBeInTheDocument();
    expect(screen.getByTestId('where')).toHaveTextContent(path);
    expect(getAccessToken()).toBe('tok-1');
  });

  it('перенаправляет ученика с чужого раздела в его пространство', async () => {
    sessionFor('student');
    renderWithProviders(<TestApp />, { route: '/teacher/users', withAuth: true });
    expect(await screen.findByText('рабочее место ученика')).toBeInTheDocument();
  });

  it('без сессии отправляет на страницу входа', async () => {
    stubFetch(() => apiError(401, 'UNAUTHORIZED', 'Нет сессии'));
    renderWithProviders(<TestApp />, { route: '/analyst/datasets', withAuth: true });
    expect(await screen.findByText('страница входа')).toBeInTheDocument();
  });

  it('при выходе вызывает /auth/logout и очищает токен', async () => {
    const fetchMock = sessionFor('teacher');
    renderWithProviders(<TestApp />, { route: '/teacher/other', withAuth: true });
    await userEvent.click(await screen.findByRole('button', { name: 'выйти' }));
    await waitFor(() => expect(screen.getByText('страница входа')).toBeInTheDocument());
    expect(fetchMock.mock.calls.some(([url]) => String(url).endsWith('/auth/logout'))).toBe(true);
    expect(getAccessToken()).toBeNull();
  });
});
