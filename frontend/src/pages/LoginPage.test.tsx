import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it } from 'vitest';
import { setAccessToken } from '../api/client';
import { apiError, jsonResponse, makeUser, renderWithProviders, stubFetch, tokenFor } from '../test/utils';
import { LoginPage } from './LoginPage';

function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/teacher/users" element={<div>кабинет преподавателя</div>} />
    </Routes>
  );
}

describe('форма входа', () => {
  beforeEach(() => setAccessToken(null));

  it('не отправляет пустую форму и подсвечивает поля', async () => {
    const fetchMock = stubFetch(() => jsonResponse({}));
    renderWithProviders(<App />, { route: '/login', withAuth: true });
    await screen.findByRole('button', { name: 'Войти' });
    await userEvent.click(screen.getByRole('button', { name: 'Войти' }));
    expect(screen.getByText('Введите логин')).toBeInTheDocument();
    expect(screen.getByText('Введите пароль')).toBeInTheDocument();
    expect(fetchMock.mock.calls.filter(([u]) => String(u).endsWith('/auth/login'))).toHaveLength(0);
  });

  it('входит и перенаправляет преподавателя в его пространство', async () => {
    const fetchMock = stubFetch((url) => (url.endsWith('/auth/login') ? jsonResponse(tokenFor(makeUser('teacher'))) : apiError(401, 'UNAUTHORIZED', 'Нет сессии')));
    renderWithProviders(<App />, { route: '/login', withAuth: true });
    await userEvent.type(await screen.findByLabelText('Логин'), 'teach');
    await userEvent.type(screen.getByLabelText('Пароль'), 'Secret123');
    await userEvent.click(screen.getByRole('button', { name: 'Войти' }));
    expect(await screen.findByText('кабинет преподавателя')).toBeInTheDocument();
    const loginCall = fetchMock.mock.calls.find(([u]) => String(u).endsWith('/auth/login'));
    expect(JSON.parse(String((loginCall?.[1] as RequestInit).body))).toEqual({ login: 'teach', password: 'Secret123' });
  });

  it('показывает ошибку сервера при неверном пароле', async () => {
    stubFetch((url) => (url.endsWith('/auth/login') ? apiError(401, 'INVALID_CREDENTIALS', 'x') : apiError(401, 'UNAUTHORIZED', 'Нет сессии')));
    renderWithProviders(<App />, { route: '/login', withAuth: true });
    await userEvent.type(await screen.findByLabelText('Логин'), 'teach');
    await userEvent.type(screen.getByLabelText('Пароль'), 'wrong');
    await userEvent.click(screen.getByRole('button', { name: 'Войти' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Неверный логин или пароль.');
  });
});
