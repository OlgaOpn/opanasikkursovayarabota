// AJAX-клиент API на основе Fetch API.
// Все запросы асинхронные, страница не перезагружается: данные приходят в JSON
// и встраиваются в DOM на клиенте.
import { auth } from './store.js';

export class ApiError extends Error {
  constructor(status, body) {
    const err = body?.error || {};
    super(err.message || `Ошибка сервера (${status})`);
    this.status = status;
    this.code = err.code;
    this.details = err.details || {};
  }
}

function buildQuery(params = {}) {
  const qs = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== '') qs.append(key, value);
  }
  const s = qs.toString();
  return s ? `?${s}` : '';
}

// Контроллеры отмены: при повторном запросе с тем же ключом (например, поиск при вводе)
// предыдущий незавершённый запрос отменяется, чтобы не было «гонки» ответов.
const pending = new Map();

export async function request(method, url, { body, params, cancelKey } = {}) {
  if (cancelKey && pending.has(cancelKey)) pending.get(cancelKey).abort();
  const controller = new AbortController();
  if (cancelKey) pending.set(cancelKey, controller);

  const headers = { Accept: 'application/json' };
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (auth.token) headers.Authorization = `Bearer ${auth.token}`;

  let response;
  try {
    response = await fetch(`/api${url}${buildQuery(params)}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    });
  } catch (e) {
    if (e.name === 'AbortError') throw e;
    throw new ApiError(0, { error: { message: 'Нет соединения с сервером' } });
  } finally {
    if (cancelKey && pending.get(cancelKey) === controller) pending.delete(cancelKey);
  }

  if (response.status === 204) return null;
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    if (response.status === 401 && auth.token) {
      auth.logout();
      window.dispatchEvent(new CustomEvent('auth:expired'));
    }
    throw new ApiError(response.status, data);
  }
  return data;
}

export const api = {
  get: (url, params, cancelKey) => request('GET', url, { params, cancelKey }),
  post: (url, body) => request('POST', url, { body }),
  put: (url, body) => request('PUT', url, { body }),
  patch: (url, body) => request('PATCH', url, { body }),
  del: (url) => request('DELETE', url),
};
