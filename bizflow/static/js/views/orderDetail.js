// Карточка заявки: состав работ, смена статуса, комментарии, история.
import { api } from '../api.js';
import { auth } from '../store.js';
import { navigate } from '../router.js';
import {
  ACTIONS, confirmDialog, emptyState, fmtDate, fmtDateTime, fmtMoney, html, isOverdue, mount,
  priorityBadge, showError, spinner, STATUS, statusBadge, toast,
} from '../ui.js';

const STATUS_BTN = {
  in_progress: 'Взять в работу', waiting: 'Ожидание', done: 'Выполнено', cancelled: 'Отменить', new: 'Вернуть в новые',
};

export async function orderDetailView(el, { id }) {
  mount(el, spinner());
  const canManage = auth.hasRole('admin', 'manager');

  async function render() {
    const [o, history] = await Promise.all([api.get(`/orders/${id}`), api.get(`/orders/${id}/history`)]);
    mount(el, html`
      <nav class="crumbs"><a href="/orders" data-link>Заявки</a> / ${o.number}</nav>
      <div class="page-head">
        <div><h1>${o.title}</h1>
        <p class="muted">${o.number} · создана ${fmtDateTime(o.created_at)}</p></div>
        <div class="actions">
          ${canManage ? html`<a class="btn" href="/orders/${o.id}/edit" data-link>Редактировать</a>` : ''}
          ${auth.hasRole('admin') ? html`<button class="btn btn--danger-ghost" id="delete">Удалить</button>` : ''}
        </div>
      </div>
      <div class="grid-main">
        <div class="stack">
          <section class="card">
            <div class="status-bar">
              <div>Статус: ${statusBadge(o.status)} &nbsp; Приоритет: ${priorityBadge(o.priority)}</div>
              <div class="status-bar__btns" id="status-btns">
                ${o.allowed_statuses
                  .filter((s) => !(s === 'in_progress' && o.status === 'done' && !canManage))
                  .map((s) => html`<button class="btn btn--sm ${s === 'done' ? 'btn--primary' : ''}" data-status="${s}">${o.status === 'done' && s === 'in_progress' ? 'Возобновить' : STATUS_BTN[s]}</button>`)}
              </div>
            </div>
            <dl class="props">
              <dt>Клиент</dt><dd><a href="/clients/${o.client_id}" data-link>${o.client_name}</a></dd>
              <dt>Исполнитель</dt><dd>${o.assignee_name || 'не назначен'}</dd>
              <dt>Срок</dt><dd class="${isOverdue(o) ? 'text-danger' : ''}">${fmtDate(o.due_date)}${isOverdue(o) ? ' (просрочена)' : ''}</dd>
              <dt>Обновлена</dt><dd>${fmtDateTime(o.updated_at)}</dd>
            </dl>
            ${o.description ? html`<p class="description">${o.description}</p>` : ''}
          </section>
          <section class="card card--flush">
            <h2 class="card__title card__title--pad">Состав работ</h2>
            ${o.items.length ? html`<div class="table-wrap"><table class="table">
              <thead><tr><th>Услуга</th><th class="num">Кол-во</th><th class="num">Цена</th><th class="num">Сумма</th></tr></thead>
              <tbody>${o.items.map((i) => html`<tr><td data-label="Услуга">${i.service_name}</td>
                <td data-label="Кол-во" class="num">${i.quantity} ${i.unit}</td><td data-label="Цена" class="num">${fmtMoney(i.unit_price)}</td>
                <td data-label="Сумма" class="num">${fmtMoney(i.amount)}</td></tr>`)}</tbody>
              <tfoot><tr><td colspan="3">Итого</td><td class="num"><b>${fmtMoney(o.total)}</b></td></tr></tfoot>
            </table></div>` : emptyState('Работы не указаны')}
          </section>
        </div>
        <aside class="card">
          <h2 class="card__title">История и комментарии</h2>
          <form id="comment-form" class="comment-form">
            <textarea name="comment" rows="2" placeholder="Добавить комментарий…" maxlength="1000" required></textarea>
            <button class="btn btn--sm btn--primary" type="submit">Отправить</button>
          </form>
          <ol class="timeline">${history.map((h) => html`<li>
            <div class="timeline__head"><b>${ACTIONS[h.action] || h.action}</b><time>${fmtDateTime(h.created_at)}</time></div>
            ${h.action === 'status_changed' ? html`<div>${STATUS[h.old_status] || '—'} → ${STATUS[h.new_status]}</div>` : ''}
            ${h.comment ? html`<div class="timeline__comment">${h.comment}</div>` : ''}
            <small class="muted">${h.user_name || 'система'}</small></li>`)}</ol>
        </aside>
      </div>`);

    el.querySelector('#status-btns').addEventListener('click', async (e) => {
      const btn = e.target.closest('[data-status]');
      if (!btn) return;
      btn.disabled = true;
      try {
        await api.patch(`/orders/${id}/status`, { status: btn.dataset.status });
        toast(`Статус изменён: ${STATUS[btn.dataset.status]}`);
        await render();
      } catch (err) { showError(err); btn.disabled = false; }
    });
    el.querySelector('#comment-form').addEventListener('submit', async (e) => {
      e.preventDefault();
      const text = e.target.comment.value.trim();
      if (!text) return;
      try {
        await api.post(`/orders/${id}/comments`, { comment: text });
        toast('Комментарий добавлен');
        await render();
      } catch (err) { showError(err); }
    });
    el.querySelector('#delete')?.addEventListener('click', async () => {
      if (!(await confirmDialog(`Удалить заявку ${o.number}? Действие необратимо.`))) return;
      try {
        await api.del(`/orders/${id}`);
        toast('Заявка удалена');
        navigate('/orders');
      } catch (err) { showError(err); }
    });
  }
  await render();
}
