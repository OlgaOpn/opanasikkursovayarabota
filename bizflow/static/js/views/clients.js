// Клиенты: список с поиском и пагинацией, создание/редактирование в модальном окне.
import { api } from '../api.js';
import { auth } from '../store.js';
import { currentQuery, updateQuery } from '../router.js';
import {
  confirmDialog, debounce, emptyState, field, html, mount, openModal, options, pagination, raw,
  showError, spinner, toast,
} from '../ui.js';

const TYPES = { company: 'Организация', person: 'Физическое лицо' };

export function clientFormBody(c = {}) {
  return html`<div class="form form--grid">
    ${field('Наименование / ФИО *', html`<input name="name" required maxlength="200" value="${c.name || ''}">`, { cls: 'span-2' })}
    ${field('Тип клиента', html`<select name="client_type">${options(TYPES, c.client_type || 'company')}</select>`)}
    ${field('ИНН', html`<input name="inn" inputmode="numeric" maxlength="12" value="${c.inn || ''}">`, { hint: '10 цифр — организация, 12 — ИП/физлицо' })}
    ${field('Телефон', html`<input name="phone" type="tel" value="${c.phone || ''}">`)}
    ${field('E-mail', html`<input name="email" type="email" value="${c.email || ''}">`)}
    ${field('Адрес', html`<input name="address" maxlength="300" value="${c.address || ''}">`, { cls: 'span-2' })}
    ${field('Примечание', html`<textarea name="note" rows="3" maxlength="2000">${c.note || ''}</textarea>`, { cls: 'span-2' })}
  </div>`;
}

export function editClient(client, onSaved) {
  openModal({
    title: client ? 'Редактирование клиента' : 'Новый клиент',
    body: clientFormBody(client || {}),
    wide: true,
    onSubmit: async (data) => {
      const saved = client ? await api.put(`/clients/${client.id}`, data) : await api.post('/clients', data);
      toast(client ? 'Данные клиента обновлены' : 'Клиент добавлен');
      onSaved?.(saved);
    },
  });
}

export async function clientsView(el) {
  const canManage = auth.hasRole('admin', 'manager');
  const state = { page: 1, sort: 'name', ...currentQuery() };
  state.page = Number(state.page) || 1;

  mount(el, html`
    <div class="page-head">
      <div><h1>Клиенты</h1><p class="muted">База клиентов компании</p></div>
      ${canManage ? html`<button class="btn btn--primary" id="add-client">+ Добавить клиента</button>` : ''}
    </div>
    <form class="filters card" id="filters" role="search">
      <input name="q" type="search" placeholder="Поиск: название, ИНН, телефон, e-mail…" value="${state.q || ''}" aria-label="Поиск">
      <select name="client_type" aria-label="Тип">${options(TYPES, state.client_type, { empty: 'Все типы' })}</select>
      <select name="sort" aria-label="Сортировка">${options({ name: 'По названию', '-created': 'Сначала новые', '-orders': 'По числу заявок' }, state.sort)}</select>
    </form>
    <div class="card card--flush"><div id="clients-table">${spinner()}</div></div>`);

  const box = el.querySelector('#clients-table');
  const form = el.querySelector('#filters');

  async function load() {
    updateQuery(state);
    box.classList.add('is-loading');
    try {
      const data = await api.get('/clients', { ...state, page_size: 10 }, 'clients-list');
      mount(box, data.items.length ? html`<div class="table-wrap"><table class="table">
        <thead><tr><th>Клиент</th><th>Тип</th><th>ИНН</th><th>Телефон</th><th>E-mail</th><th class="num">Заявок</th>
        ${canManage ? html`<th></th>` : ''}</tr></thead>
        <tbody>${data.items.map((c) => html`<tr>
          <td data-label="Клиент"><a href="/clients/${c.id}" data-link><b>${c.name}</b></a></td>
          <td data-label="Тип">${TYPES[c.client_type]}</td>
          <td data-label="ИНН">${c.inn || '—'}</td>
          <td data-label="Телефон">${c.phone || '—'}</td>
          <td data-label="E-mail">${c.email || '—'}</td>
          <td data-label="Заявок" class="num">${c.orders_count}</td>
          ${canManage ? html`<td class="row-actions">
            <button class="btn btn--sm" data-edit="${c.id}">Изменить</button>
            <button class="btn btn--sm btn--danger-ghost" data-delete="${c.id}" ${c.orders_count ? raw('disabled title="Есть заявки"') : ''}>Удалить</button></td>` : ''}
        </tr>`)}</tbody></table></div>${pagination(data)}` : emptyState('Клиенты не найдены'));
      box._items = data.items;
    } catch (err) { showError(err); } finally { box.classList.remove('is-loading'); }
  }

  form.addEventListener('submit', (e) => e.preventDefault());
  form.addEventListener('change', (e) => {
    if (e.target.name === 'q') return;
    state[e.target.name] = e.target.value; state.page = 1; load();
  });
  form.q.addEventListener('input', debounce(() => { state.q = form.q.value.trim(); state.page = 1; load(); }));
  el.querySelector('#add-client')?.addEventListener('click', () => editClient(null, load));
  box.addEventListener('click', async (e) => {
    const t = e.target.closest('button');
    if (!t) return;
    if (t.dataset.page) { state.page = Number(t.dataset.page); load(); }
    if (t.dataset.edit) editClient(box._items.find((c) => c.id === Number(t.dataset.edit)), load);
    if (t.dataset.delete) {
      const c = box._items.find((x) => x.id === Number(t.dataset.delete));
      if (!(await confirmDialog(`Удалить клиента «${c.name}»?`))) return;
      try { await api.del(`/clients/${c.id}`); toast('Клиент удалён'); load(); } catch (err) { showError(err); }
    }
  });
  await load();
}
