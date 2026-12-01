// Карточка клиента и его заявки.
import { api } from '../api.js';
import { auth } from '../store.js';
import { emptyState, fmtDate, fmtDateTime, fmtMoney, html, mount, spinner, statusBadge } from '../ui.js';
import { editClient } from './clients.js';

export async function clientDetailView(el, { id }) {
  mount(el, spinner());
  const canManage = auth.hasRole('admin', 'manager');

  async function render() {
    const [c, orders] = await Promise.all([
      api.get(`/clients/${id}`),
      api.get('/orders', { client_id: id, page_size: 50 }),
    ]);
    const sum = orders.items.filter((o) => o.status === 'done').reduce((a, o) => a + o.total, 0);
    mount(el, html`
      <nav class="crumbs"><a href="/clients" data-link>Клиенты</a> / ${c.name}</nav>
      <div class="page-head">
        <div><h1>${c.name}</h1><p class="muted">${c.client_type === 'company' ? 'Организация' : 'Физическое лицо'} · в базе с ${fmtDateTime(c.created_at)}</p></div>
        ${canManage ? html`<div class="actions">
          <button class="btn" id="edit">Редактировать</button>
          <a class="btn btn--primary" href="/orders/new?client_id=${c.id}" data-link>+ Заявка</a></div>` : ''}
      </div>
      <div class="grid-main">
        <section class="card card--flush">
          <h2 class="card__title card__title--pad">Заявки клиента</h2>
          ${orders.items.length ? html`<div class="table-wrap"><table class="table"><thead><tr>
            <th>Номер</th><th>Тема</th><th>Статус</th><th>Создана</th><th class="num">Сумма</th></tr></thead>
            <tbody>${orders.items.map((o) => html`<tr>
              <td data-label="Номер"><a href="/orders/${o.id}" data-link>${o.number}</a></td><td data-label="Тема">${o.title}</td>
              <td data-label="Статус">${statusBadge(o.status)}</td><td data-label="Создана">${fmtDate(o.created_at)}</td>
              <td data-label="Сумма" class="num">${fmtMoney(o.total)}</td></tr>`)}</tbody></table></div>`
            : emptyState(auth.hasRole('employee') ? 'Нет заявок клиента, назначенных вам' : 'У клиента пока нет заявок')}
        </section>
        <aside class="card">
          <h2 class="card__title">Контакты</h2>
          <dl class="props props--col">
            <dt>ИНН</dt><dd>${c.inn || '—'}</dd>
            <dt>Телефон</dt><dd>${c.phone || '—'}</dd>
            <dt>E-mail</dt><dd>${c.email || '—'}</dd>
            <dt>Адрес</dt><dd>${c.address || '—'}</dd>
            <dt>Выполнено работ на сумму</dt><dd><b>${fmtMoney(sum)}</b></dd>
          </dl>
          ${c.note ? html`<p class="description">${c.note}</p>` : ''}
        </aside>
      </div>`);
    el.querySelector('#edit')?.addEventListener('click', () => editClient(c, render));
  }
  await render();
}
