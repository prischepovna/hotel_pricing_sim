import type { ApiErrorBody, TokenOut } from './types';

export const API_BASE = '/api/v1';

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: unknown;
  readonly correlationId: string | null;

  constructor(
    status: number,
    code: string,
    message: string,
    details: unknown = null,
    correlationId: string | null = null,
  ) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.details = details;
    this.correlationId = correlationId;
  }
}

let accessToken: string | null = null;
let authLostHandler: (() => void) | null = null;
let refreshInFlight: Promise<TokenOut | null> | null = null;

export const setAccessToken = (token: string | null): void => {
  accessToken = token;
};
export const getAccessToken = (): string | null => accessToken;
export const setAuthLostHandler = (handler: (() => void) | null): void => {
  authLostHandler = handler;
};

function isErrorBody(value: unknown): value is Partial<ApiErrorBody> {
  return typeof value === 'object' && value !== null && 'code' in value;
}

async function toApiError(res: Response): Promise<ApiError> {
  let body: unknown = null;
  try {
    body = await res.json();
  } catch {
    body = null;
  }
  if (isErrorBody(body)) {
    return new ApiError(
      res.status,
      String(body.code),
      typeof body.message === 'string' ? body.message : res.statusText,
      body.details ?? null,
      typeof body.correlation_id === 'string' ? body.correlation_id : null,
    );
  }
  return new ApiError(res.status, `HTTP_${res.status}`, res.statusText || 'Ошибка запроса');
}

async function send(path: string, init: RequestInit): Promise<Response> {
  const headers = new Headers(init.headers);
  if (accessToken) headers.set('Authorization', `Bearer ${accessToken}`);
  try {
    return await fetch(`${API_BASE}${path}`, { ...init, headers, credentials: 'include' });
  } catch {
    throw new ApiError(0, 'NETWORK_ERROR', 'Не удалось связаться с сервером');
  }
}

/** Обновляет access-токен по refresh-cookie. Параллельные вызовы объединяются. */
export function refreshSession(): Promise<TokenOut | null> {
  refreshInFlight ??= (async () => {
    try {
      const res = await send('/auth/refresh', { method: 'POST' });
      if (!res.ok) {
        accessToken = null;
        return null;
      }
      const data = (await res.json()) as TokenOut;
      accessToken = data.access_token;
      return data;
    } catch {
      accessToken = null;
      return null;
    } finally {
      refreshInFlight = null;
    }
  })();
  return refreshInFlight;
}

const NO_REFRESH = ['/auth/login', '/auth/refresh'];

async function request(path: string, init: RequestInit): Promise<Response> {
  let res = await send(path, init);
  if (res.status === 401 && !NO_REFRESH.includes(path)) {
    const renewed = await refreshSession();
    if (renewed) {
      res = await send(path, init);
    } else {
      authLostHandler?.();
    }
  }
  if (!res.ok) throw await toApiError(res);
  return res;
}

type Query = Record<string, string | number | boolean | undefined | null>;

export function withQuery(path: string, query?: Query): string {
  if (!query) return path;
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== null && value !== '') params.set(key, String(value));
  }
  const qs = params.toString();
  return qs ? `${path}?${qs}` : path;
}

async function json<T>(path: string, method: string, body?: unknown): Promise<T> {
  const init: RequestInit = { method };
  if (body !== undefined) {
    init.headers = { 'Content-Type': 'application/json' };
    init.body = JSON.stringify(body);
  }
  const res = await request(path, init);
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export const api = {
  get: <T>(path: string, query?: Query) => json<T>(withQuery(path, query), 'GET'),
  post: <T>(path: string, body?: unknown) => json<T>(path, 'POST', body),
  put: <T>(path: string, body?: unknown) => json<T>(path, 'PUT', body),
  delete: (path: string) => json<void>(path, 'DELETE'),
  upload: async <T>(path: string, form: FormData): Promise<T> => {
    const res = await request(path, { method: 'POST', body: form });
    return (await res.json()) as T;
  },
  blob: async (path: string): Promise<Blob> => (await request(path, { method: 'GET' })).blob(),
};
