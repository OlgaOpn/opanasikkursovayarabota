// Точка входа SPA: макет приложения, меню, регистрация маршрутов.
import { auth } from './store.js';
import { navigate, route, setNavigateHook, setNotFound, startRouter } from './router.js';
import { html, mount, ROLES, toast } from './ui.js';
import { loginView, registerView } from './views/auth.js';
import { dashboardView } from './views/dashboard.js';
import { ordersView } from './views/orders.js';
import { orderDetailView } from './views/orderDetail.js';
import { orderFormView } from './views/orderForm.js';
import { clientsView } from './views/clients.js';
import { clientDetailView } from './views/clientDetail.js';
import { servicesView } from './views/services.js';
import { usersView } from './views/users.js';
import { profileView } from './views/profile.js';
import { notFoundView } from './views/notFound.js';

const MENU = [
  { href: '/', label: 'Главная', icon: '◧' },
  { href: '/orders', label: 'Заявки', icon: '☰' },
  { href: '/clients', label: 'Клиенты', icon: '◉' },
  { href: '/services', label: 'Услуги', icon: '₽' },
  { href: '/users', label: 'Пользователи', icon: '⚙', roles: ['admin'] },
];

route('/login', loginView, { guest: true });
route('/register', registerView, { guest: true });
route('/', dashboardView);
route('/orders', ordersView);
route('/orders/new', orderFormView, { roles: ['admin', 'manager'] });
route('/orders/:id/edit', orderFormView, { roles: ['admin', 'manager'] });
route('/orders/:id', orderDetailView);
route('/clients', clientsView);
route('/clients/:id', clientDetailView);
route('/services', servicesView);
route('/users', usersView, { roles: ['admin'] });
route('/profile', profileView);
setNotFound(notFoundView);

const root = document.getElementById('root');
let cleanup = null;

function renderShell() {
  const u = auth.user;
  mount(root, html`
    <div class="layout">
      <aside class="sidebar" id="sidebar">
        <a href="/" data-link class="brand"><span class="brand__logo">B</span> BizFlow</a>
        <nav class="menu" aria-label="Основное меню">
          ${MENU.filter((m) => !m.roles || auth.hasRole(...m.roles)).map((m) => html`
            <a href="${m.href}" data-link class="menu__item" data-path="${m.href}">
              <span class="menu__icon" aria-hidden="true">${m.icon}</span>${m.label}</a>`)}
        </nav>
        <div class="sidebar__footer">ООО «ТехноСервис»</div>
      </aside>
      <div class="main">
        <header class="topbar">
          <button class="icon-btn topbar__burger" id="burger" aria-label="Меню">☰</button>
          <div class="topbar__spacer"></div>
          <a href="/profile" data-link class="user-chip" title="Профиль">
            <span class="avatar">${u.full_name.slice(0, 1)}</span>
            <span class="user-chip__text"><b>${u.full_name}</b><small>${ROLES[u.role]}</small></span>
          </a>
          <button class="btn btn--ghost btn--sm" id="logout">Выйти</button>
        </header>
        <main id="content" class="content" tabindex="-1"></main>
      </div>
    </div>`);
  root.querySelector('#logout').addEventListener('click', () => {
    auth.logout();
    toast('Вы вышли из системы');
    navigate('/login');
  });
  root.querySelector('#burger').addEventListener('click', () =>
    root.querySelector('#sidebar').classList.toggle('is-open'));
}

function highlightMenu() {
  const path = location.pathname;
  root.querySelectorAll('.menu__item').forEach((a) => {
    const p = a.dataset.path;
    a.classList.toggle('is-active', p === '/' ? path === '/' : path.startsWith(p));
  });
  root.querySelector('#sidebar')?.classList.remove('is-open');
}

setNavigateHook(async (view, params, meta) => {
  if (typeof cleanup === 'function') cleanup();
  cleanup = null;
  let container;
  if (meta?.guest) {
    mount(root, html`<div class="auth-page" id="content"></div>`);
    container = root.querySelector('#content');
  } else {
    if (!root.querySelector('.layout')) renderShell();
    highlightMenu();
    container = root.querySelector('#content');
  }
  window.scrollTo(0, 0);
  try {
    cleanup = await view(container, params);
  } catch (err) {
    if (err?.name !== 'AbortError') {
      mount(container, html`<div class="card error-box">Не удалось загрузить данные: ${err.message}</div>`);
    }
  }
});

window.addEventListener('auth:expired', () => {
  toast('Сессия завершена. Войдите снова', 'error');
  navigate('/login');
});

startRouter();
