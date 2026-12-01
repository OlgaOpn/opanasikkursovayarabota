// Клиентский маршрутизатор SPA на основе History API.
// Переход между разделами не перезагружает страницу: меняется URL и
// перерисовывается только область контента.
import { auth } from './store.js';

const routes = [];
let notFoundView = null;
let onNavigate = null;

export function route(pattern, view, { roles = null, guest = false } = {}) {
  const keys = [];
  const regex = new RegExp(
    '^' + pattern.replace(/:(\w+)/g, (_, k) => { keys.push(k); return '([^/]+)'; }) + '/?$'
  );
  routes.push({ regex, keys, view, roles, guest });
}

export function setNotFound(view) { notFoundView = view; }
export function setNavigateHook(fn) { onNavigate = fn; }

export function navigate(path, { replace = false } = {}) {
  if (replace) history.replaceState({}, '', path);
  else history.pushState({}, '', path);
  resolve();
}

export function currentQuery() {
  return Object.fromEntries(new URLSearchParams(location.search));
}

// Обновляет строку запроса без перерисовки (сохранение фильтров в URL)
export function updateQuery(params) {
  const qs = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== '' && v != null) qs.set(k, v);
  const s = qs.toString();
  history.replaceState({}, '', location.pathname + (s ? `?${s}` : ''));
}

export async function resolve() {
  const path = location.pathname;
  for (const r of routes) {
    const m = path.match(r.regex);
    if (!m) continue;
    if (r.guest && auth.isAuthenticated) return navigate('/', { replace: true });
    if (!r.guest && !auth.isAuthenticated) {
      return navigate(`/login?next=${encodeURIComponent(path)}`, { replace: true });
    }
    if (r.roles && !auth.hasRole(...r.roles)) return onNavigate?.(notFoundView, { forbidden: true }, r);
    const params = Object.fromEntries(r.keys.map((k, i) => [k, decodeURIComponent(m[i + 1])]));
    return onNavigate?.(r.view, params, r);
  }
  return onNavigate?.(notFoundView, {}, { guest: !auth.isAuthenticated });
}

export function startRouter() {
  window.addEventListener('popstate', resolve);
  // Перехват кликов по внутренним ссылкам с атрибутом data-link
  document.addEventListener('click', (e) => {
    const a = e.target.closest('a[data-link]');
    if (!a || e.ctrlKey || e.metaKey || e.shiftKey || a.target === '_blank') return;
    e.preventDefault();
    navigate(a.getAttribute('href'));
  });
  resolve();
}
