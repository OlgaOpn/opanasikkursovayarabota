// Профиль текущего пользователя: изменение данных и пароля.
import { api } from '../api.js';
import { auth } from '../store.js';
import { clearFieldErrors, field, fmtDate, formData, html, mount, ROLES, showError, showFieldErrors, spinner, toast } from '../ui.js';

export async function profileView(el) {
  mount(el, spinner());
  const me = await api.get('/auth/me');
  auth.setUser(me);
  mount(el, html`
    <div class="page-head"><div><h1>Профиль</h1>
      <p class="muted">${ROLES[me.role]} · зарегистрирован ${fmtDate(me.created_at)}</p></div></div>
    <div class="grid-2">
      <form class="card form" id="profile-form" novalidate>
        <h2 class="card__title">Личные данные</h2>
        ${field('E-mail', html`<input value="${me.email}" disabled>`)}
        ${field('ФИО', html`<input name="full_name" required value="${me.full_name}">`)}
        ${field('Телефон', html`<input name="phone" type="tel" value="${me.phone || ''}">`)}
        <button class="btn btn--primary" type="submit">Сохранить</button>
      </form>
      <form class="card form" id="password-form" novalidate>
        <h2 class="card__title">Смена пароля</h2>
        ${field('Текущий пароль', html`<input name="current_password" type="password" autocomplete="current-password" required>`)}
        ${field('Новый пароль', html`<input name="new_password" type="password" autocomplete="new-password" required>`,
          { hint: 'Не менее 8 символов, буквы и цифры' })}
        <button class="btn btn--primary" type="submit">Изменить пароль</button>
      </form>
    </div>`);

  el.querySelectorAll('form').forEach((form) => form.addEventListener('submit', async (e) => {
    e.preventDefault();
    clearFieldErrors(form);
    try {
      const user = await api.put('/auth/me', formData(form));
      auth.setUser(user);
      document.querySelector('.user-chip b').textContent = user.full_name;
      toast(form.id === 'password-form' ? 'Пароль изменён' : 'Данные сохранены');
      if (form.id === 'password-form') form.reset();
    } catch (err) {
      showFieldErrors(form, err.details || {});
      showError(err);
    }
  }));
}
