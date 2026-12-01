// Список заявок: поиск «на лету», фильтры, сортировка, пагинация — всё через AJAX.
import { api } from '../api.js';
import { auth } from '../store.js';
import { currentQuery, navigate, updateQuery } from '../router.js';
import {
  debounce, emptyState, fmtDate, fmtMoney, html, isOverdue, mount, options, pagination,
  PRIORITY, priorityBadge, showError, spinner, STATUS, statusBadge,
} from '../ui.js';

const SORTS = {
  '-created': 'Сначала новые', created: 'Сначала старые', due: 'По сроку',
  '-priority': 'По приоритету', '-total': 'По сумме',
};

export async function ordersView(el) {
  const canManage = auth.hasRole('admin', 'manager');
  const state = { page: 1, sort: '-created', ...currentQuery() };
  state.page = Number(state.page) || 1;
  const assignees = canManage ? await api.get('/users/lookup') : [];

  mount(el, html`
    <div class="page-head">
      <div><h1>Заявки</h1><p class="muted">${canManage ? 'Все обращения клиентов' : 'Заявки, назначенные вам'}</p></div>
      ${canManage ? html`<a class="btn btn--primary" href="/orders/new" data-link>+ Новая заявка</a>` : ''}
    </div>
    <form class="filters card" id="filters" role="search">
      <input name="q" type="search" placeholder="Поиск: номер, тема, клиент…" value="${state.q || ''}" aria-label="Поиск">
      <select name="status" aria-label="Статус">${options(STATUS, state.status, { empty: 'Все статусы' })}</select>
      <select name="priority" aria-label="Приоритет">${options(PRIORITY, state.priority, { empty: 'Любой приоритет' })}</select>
      ${canManage ? html`<select name="assignee_id" aria-label="Исполнитель">${options(
        assignees.map((u) => [u.id, u.full_name]), state.assignee_id, { empty: 'Все исполнители' })}</select>` : ''}
      <select name="sort" aria-label="Сортировка">${options(SORTS, state.sort)}</select>
      <label class="check"><input type="checkbox" name="overdue" value="1" ${state.overdue === '1' ? 'checked' : ''}> Просроченные</label>
    </form>
    <div class="card card--flush"><div id="orders-table"></div></div>`);

  const box = el.querySelector('#orders-table');
  const form = el.querySelector('#filters');

  async function load() {
    updateQuery(state);
    box.classList.add('is-loading');
    if (!box.innerHTML) mount(box, spinner());
    try {
      const data = await api.get('/orders', { ...state, page_size: 10 }, 'orders-list');
      mount(box, data.items.length ? html`
        <div class="table-wrap"><table class="table">
          <thead><tr><th>Номер</th><th>Тема</th><th>Клиент</th><th>Статус</th><th>Приоритет</th>
          <th>Исполнитель</th><th>Срок</th><th class="num">Сумма</th></tr></thead>
          <tbody>${data.items.map((o) => html`
            <tr class="row-link" data-href="/orders/${o.id}">
              <td data-label="Номер" class="nowrap"><a href="/orders/${o.id}" data-link><b>${o.number}</b></a></td>
              <td data-label="Тема">${o.title}</td>
              <td data-label="Клиент">${o.client_name}</td>
              <td data-label="Статус">${statusBadge(o.status)}</td>
              <td data-label="Приоритет">${priorityBadge(o.priority)}</td>
              <td data-label="Исполнитель">${o.assignee_name || html`<span class="muted">не назначен</span>`}</td>
              <td data-label="Срок" class="${isOverdue(o) ? 'text-danger' : ''}">${fmtDate(o.due_date)}</td>
              <td data-label="Сумма" class="num">${fmtMoney(o.total)}</td>
            </tr>`)}</tbody>
        </table></div>${pagination(data)}` : emptyState('Заявки не найдены. Измените условия поиска.'));
    } catch (err) {
      showError(err);
    } finally {
      box.classList.remove('is-loading');
    }
  }

  const reload = () => { state.page = 1; load(); };
  form.addEventListener('submit', (e) => e.preventDefault());
  form.addEventListener('change', (e) => {
    const t = e.target;
    if (t.name === 'q') return;
    state[t.name] = t.type === 'checkbox' ? (t.checked ? '1' : '') : t.value;
    reload();
  });
  form.q.addEventListener('input', debounce(() => { state.q = form.q.value.trim(); reload(); }, 300));
  box.addEventListener('click', (e) => {
    const pageBtn = e.target.closest('[data-page]');
    if (pageBtn) { state.page = Number(pageBtn.dataset.page); load(); return; }
    const row = e.target.closest('.row-link');
    if (row && !e.target.closest('a')) navigate(row.dataset.href);
  });
  await load();
}
