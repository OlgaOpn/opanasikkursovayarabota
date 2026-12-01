// Экраны входа и регистрации (доступны гостю).
import { api } from '../api.js';
import { auth } from '../store.js';
import { currentQuery, navigate } from '../router.js';
import { clearFieldErrors, field, formData, html, mount, showError, showFieldErrors, toast } from '../ui.js';

function authCard(title, subtitle, body, footer) {
  return html`
    <div class="auth-card card">
      <div class="auth-card__brand"><span class="brand__logo">B</span> BizFlow</div>
      <h1>${title}</h1>
      <p class="muted">${subtitle}</p>
      ${body}
      <p class="auth-card__footer">${footer}</p>
    </div>`;
}

async function submitAuth(form, url, successText) {
  clearFieldErrors(form);
  const btn = form.querySelector('[type=submit]');
  btn.disabled = true;
  try {
    const { token, user } = await api.post(url, formData(form));
    auth.login(token, user);
    toast(successText);
    const next = currentQuery().next;
    navigate(next && next.startsWith('/') && !next.startsWith('//') ? next : '/');
  } catch (err) {
    showFieldErrors(form, err.details || {});
    showError(err);
  } finally {
    btn.disabled = false;
  }
}

export function loginView(el) {
  mount(el, authCard('Вход в систему', 'Учёт клиентов, заявок и работ компании', html`
    <form id="login-form" class="form" novalidate>
      ${field('E-mail', html`<input name="email" type="email" autocomplete="username" required>`)}
      ${field('Пароль', html`<input name="password" type="password" autocomplete="current-password" required>`)}
      <button class="btn btn--primary btn--block" type="submit">Войти</button>
    </form>
    <details class="demo">
      <summary>Демо-доступ</summary>
      <ul>
        <li>Администратор: admin@bizflow.local / Admin123</li>
        <li>Менеджер: manager@bizflow.local / Manager123</li>
        <li>Сотрудник: ivanov@bizflow.local / Employee123</li>
      </ul>
    </details>`, html`Нет учётной записи? <a href="/register" data-link>Зарегистрироваться</a>`));
  el.querySelector('form').addEventListener('submit', (e) => {
    e.preventDefault();
    submitAuth(e.target, '/auth/login', 'Добро пожаловать!');
  });
}

export function registerView(el) {
  mount(el, authCard('Регистрация сотрудника', 'После регистрации администратор может изменить вашу роль', html`
    <form id="register-form" class="form" novalidate>
      ${field('ФИО', html`<input name="full_name" required autocomplete="name">`)}
      ${field('E-mail', html`<input name="email" type="email" required autocomplete="email">`)}
      ${field('Телефон', html`<input name="phone" type="tel" placeholder="+7 (900) 000-00-00" autocomplete="tel">`)}
      ${field('Пароль', html`<input name="password" type="password" required autocomplete="new-password">`,
        { hint: 'Не менее 8 символов, буквы и цифры' })}
      <button class="btn btn--primary btn--block" type="submit">Создать учётную запись</button>
    </form>`, html`Уже зарегистрированы? <a href="/login" data-link>Войти</a>`));
  el.querySelector('form').addEventListener('submit', (e) => {
    e.preventDefault();
    submitAuth(e.target, '/auth/register', 'Регистрация прошла успешно');
  });
}
