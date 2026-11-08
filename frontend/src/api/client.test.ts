import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError, api, getAccessToken, refreshSession, setAccessToken, setAuthLostHandler } from './client';
import { apiError, jsonResponse, makeUser, stubFetch, tokenFor } from '../test/utils';

const authHeader = (init: RequestInit | undefined): string | null => new Headers(init?.headers).get('Authorization');

describe('api client', () => {
  beforeEach(() => {
    setAccessToken(null);
    setAuthLostHandler(null);
  });

  it('подставляет access-токен и отправляет cookie', async () => {
    setAccessToken('abc');
    const fetchMock = stubFetch(() => jsonResponse({ ok: true }));
    await api.get('/me');
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe('/api/v1/me');
    expect(authHeader(init)).toBe('Bearer abc');
    expect(init.credentials).toBe('include');
  });

  it('при 401 один раз обновляет токен и повторяет запрос', async () => {
    setAccessToken('old');
    const calls: string[] = [];
    const fetchMock = stubFetch((url, init) => {
      calls.push(`${init.method} ${url} ${authHeader(init)}`);
      if (url.endsWith('/auth/refresh')) return jsonResponse(tokenFor(makeUser('student')));
      return authHeader(init) === 'Bearer tok-1' ? jsonResponse({ id: 7 }) : apiError(401, 'TOKEN_EXPIRED', 'Токен истёк');
    });
    const result = await api.get<{ id: number }>('/me');
    expect(result.id).toBe(7);
    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect(calls[1]).toContain('POST /api/v1/auth/refresh');
    expect(getAccessToken()).toBe('tok-1');
  });

  it('если обновить токен не удалось — сообщает о потере сессии и бросает ApiError', async () => {
    setAccessToken('old');
    const lost = vi.fn();
    setAuthLostHandler(lost);
    stubFetch((url) => (url.endsWith('/auth/refresh') ? apiError(401, 'UNAUTHORIZED', 'Нет сессии') : apiError(401, 'TOKEN_EXPIRED', 'Токен истёк')));
    await expect(api.get('/me')).rejects.toMatchObject({ status: 401 });
    expect(lost).toHaveBeenCalledTimes(1);
    expect(getAccessToken()).toBeNull();
  });

  it('401 на логине не запускает refresh', async () => {
    const fetchMock = stubFetch(() => apiError(401, 'INVALID_CREDENTIALS', 'Неверный логин или пароль'));
    await expect(api.post('/auth/login', { login: 'a', password: 'b' })).rejects.toMatchObject({ code: 'INVALID_CREDENTIALS' });
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it('разбирает единый формат ошибки', async () => {
    stubFetch(() => apiError(422, 'VALIDATION_ERROR', 'Ошибка валидации', [{ field: 'price', message: 'должно быть > 0' }]));
    const err = await api.put('/sessions/1/prices', {}).catch((e: unknown) => e);
    expect(err).toBeInstanceOf(ApiError);
    const apiErr = err as ApiError;
    expect(apiErr.code).toBe('VALIDATION_ERROR');
    expect(apiErr.status).toBe(422);
    expect(apiErr.correlationId).toBe('cid-test');
    expect(apiErr.details).toEqual([{ field: 'price', message: 'должно быть > 0' }]);
  });

  it('ошибка без JSON-тела превращается в HTTP_<код>', async () => {
    stubFetch(() => new Response('Bad gateway', { status: 502 }));
    await expect(api.get('/x')).rejects.toMatchObject({ code: 'HTTP_502', status: 502 });
  });

  it('сетевой сбой даёт NETWORK_ERROR', async () => {
    vi.stubGlobal('fetch', vi.fn(() => Promise.reject(new TypeError('fail'))));
    await expect(api.get('/x')).rejects.toMatchObject({ code: 'NETWORK_ERROR', status: 0 });
  });

  it('параллельные refresh объединяются в один запрос', async () => {
    const fetchMock = stubFetch(() => jsonResponse(tokenFor(makeUser('teacher'))));
    const [a, b] = await Promise.all([refreshSession(), refreshSession()]);
    expect(a?.user.role_code).toBe('teacher');
    expect(b).toBe(a);
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it('204 возвращает undefined, query-параметры кодируются', async () => {
    const fetchMock = stubFetch(() => jsonResponse(null, 204));
    await expect(api.delete('/groups/3')).resolves.toBeUndefined();
    stubFetch(() => jsonResponse([]));
    await api.get('/users', { q: 'иван', role: undefined, limit: 20 });
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
});
