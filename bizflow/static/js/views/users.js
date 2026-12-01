// Администрирование пользователей: роли, блокировка, сброс пароля.
import { api } from '../api.js';
import { auth } from '../store.js';
import {
  confirmDialog, debounce, emptyState, field, fmtDate, html, mount, openModal, options,
  pagination, ROLES, showError, spinner, toast,
} from '../ui.js';

export async function usersView(el) {
  const state = { page: 1, q: '', role: '' };
  mount(el, html`
    <div class="page-head">
      <div><h1>Пользователи</h1><p class="muted">Учётные записи сотрудников и их роли</p></div>
      <button class="btn btn--primary" id="add">+ Добавить пользователя</button>
    </div>
    <form class="filters card" id="filters" role="search">
      <input name="q" type="search" placeholder="Поиск по ФИО или e-mail" aria-label="Поиск">
      <select name="role" aria-label="Роль">${options(ROLES, '', { empty: 'Все роли' })}</select>
    </form>
    <div class="card card--flush"><div id="users-table">${spinner()}</div></div>`);
  const box = el.querySelector('#users-table');
  const form = el.querySelector('#filters');

  function edit(u) {
    openModal({
      title: u ? 'Редактирование пользователя' : 'Новый пользователь',
      wide: true,
      body: html`<div class="form form--grid">
        ${field('ФИО *', html`<input name="full_name" required value="${u?.full_name || ''}">`, { cls: 'span-2' })}
        ${field('E-mail *', html`<input name="email" type="email" required value="${u?.email || ''}">`)}
        ${field('Телефон', html`<input name="phone" type="tel" value="${u?.phone || ''}">`)}
        ${field('Роль *', html`<select name="role">${options(ROLES, u?.role || 'employee')}</select>`)}
        ${field(u ? 'Новый пароль' : 'Пароль *', html`<input name="password" type="password" autocomplete="new-password">`,
          { hint: u ? 'Оставьте пустым, чтобы не менять' : 'Не менее 8 символов, буквы и цифры' })}
        <label class="check span-2"><input type="checkbox" name="is_active" ${!u || u.is_active ? 'checked' : ''}> Учётная запись активна</label>
      </div>`,
      onSubmit: async (data) => {
        if (u && !data.password) delete data.password;
        if (u) await api.put(`/users/${u.id}`, data); else await api.post('/users', data);
        toast('Пользователь сохранён');
        load();
      },
    });
  }

  async function load() {
    try {
      const data = await api.get('/users', { ...state, page_size: 10 }, 'users-list');
      box._items = data.items;
      mount(box, data.items.length ? html`<div class="table-wrap"><table class="table">
        <thead><tr><th>ФИО</th><th>E-mail</th><th>Телефон</th><th>Роль</th><th>Статус</th><th>Создан</th><th></th></tr></thead>
        <tbody>${data.items.map((u) => html`<tr class="${u.is_active ? '' : 'is-muted'}">
          <td data-label="ФИО"><b>${u.full_name}</b></td><td data-label="E-mail">${u.email}</td>
          <td data-label="Телефон">${u.phone || '—'}</td><td data-label="Роль">${ROLES[u.role]}</td>
          <td data-label="Статус">${u.is_active ? 'Активен' : 'Заблокирован'}</td><td data-label="Создан">${fmtDate(u.created_at)}</td>
          <td class="row-actions"><button class="btn btn--sm" data-edit="${u.id}">Изменить</button>
          ${u.id !== auth.user.id ? html`<button class="btn btn--sm btn--danger-ghost" data-delete="${u.id}">Удалить</button>` : ''}</td>
        </tr>`)}</tbody></table></div>${pagination(data)}` : emptyState('Пользователи не найдены'));
    } catch (err) { showError(err); }
  }

  el.querySelector('#add').addEventListener('click', () => edit(null));
  form.addEventListener('submit', (e) => e.preventDefault());
  form.role.addEventListener('change', () => { state.role = form.role.value; state.page = 1; load(); });
  form.q.addEventListener('input', debounce(() => { state.q = form.q.value.trim(); state.page = 1; load(); }));
  box.addEventListener('click', async (e) => {
    const b = e.target.closest('button');
    if (!b) return;
    if (b.dataset.page) { state.page = Number(b.dataset.page); load(); return; }
    const u = box._items.find((x) => x.id === Number(b.dataset.edit || b.dataset.delete));
    if (b.dataset.edit) edit(u);
    if (b.dataset.delete && await confirmDialog(`Удалить пользователя ${u.full_name}? Его заявки останутся без исполнителя.`)) {
      try { await api.del(`/users/${u.id}`); toast('Пользователь удалён'); load(); } catch (err) { showError(err); }
    }
  });
  await load();
}
