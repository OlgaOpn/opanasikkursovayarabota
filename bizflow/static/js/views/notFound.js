import { auth } from '../store.js';
import { html, mount } from '../ui.js';

export function notFoundView(el, { forbidden } = {}) {
  mount(el, html`<div class="card not-found">
    <h1>${forbidden ? '403' : '404'}</h1>
    <p>${forbidden ? 'У вас нет доступа к этому разделу.' : 'Страница не найдена.'}</p>
    <a class="btn btn--primary" href="${auth.isAuthenticated ? '/' : '/login'}" data-link>На главную</a>
  </div>`);
}
