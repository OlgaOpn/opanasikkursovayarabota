// Форма создания/редактирования заявки с динамическим составом работ и расчётом суммы.
import { api } from '../api.js';
import { currentQuery, navigate } from '../router.js';
import {
  clearFieldErrors, field, fmtMoney, formData, html, mount, options, PRIORITY,
  showError, showFieldErrors, spinner, toast,
} from '../ui.js';

export async function orderFormView(el, { id } = {}) {
  mount(el, spinner());
  const isEdit = Boolean(id);
  const [clients, assignees, services, order] = await Promise.all([
    api.get('/clients', { page_size: 100, sort: 'name' }),
    api.get('/users/lookup'),
    api.get('/services', { active: '1' }),
    isEdit ? api.get(`/orders/${id}`) : Promise.resolve(null),
  ]);
  const o = order || { priority: 'normal', items: [], client_id: currentQuery().client_id };
  const priceOf = Object.fromEntries(services.map((s) => [s.id, s.price]));
  // при редактировании сохраняем зафиксированные цены уже добавленных позиций
  o.items.forEach((i) => { priceOf[i.service_id] ??= i.unit_price; });

  const itemRow = (item = {}) => html`
    <div class="item-row">
      <select name="service_id" aria-label="Услуга" required>${options(
        services.map((s) => [s.id, `${s.name} — ${fmtMoney(s.price)}/${s.unit}`]), item.service_id, { empty: 'Выберите услугу' })}</select>
      <input name="quantity" type="number" min="1" max="10000" value="${item.quantity || 1}" aria-label="Количество">
      <span class="item-row__sum">—</span>
      <button type="button" class="icon-btn" data-remove aria-label="Удалить позицию">✕</button>
    </div>`;

  mount(el, html`
    <nav class="crumbs"><a href="/orders" data-link>Заявки</a> / ${isEdit ? o.number : 'Новая заявка'}</nav>
    <div class="page-head"><h1>${isEdit ? 'Редактирование заявки' : 'Новая заявка'}</h1></div>
    <form id="order-form" class="card form form--grid" novalidate>
      ${field('Тема заявки *', html`<input name="title" required maxlength="200" value="${o.title || ''}">`, { cls: 'span-2' })}
      ${field('Клиент *', html`<select name="client_id" required>${options(
        clients.items.map((c) => [c.id, c.name]), o.client_id, { empty: 'Выберите клиента' })}</select>`)}
      ${field('Исполнитель', html`<select name="assignee_id">${options(
        assignees.map((u) => [u.id, u.full_name]), o.assignee_id, { empty: 'Не назначен' })}</select>`)}
      ${field('Приоритет', html`<select name="priority">${options(PRIORITY, o.priority)}</select>`)}
      ${field('Срок выполнения', html`<input name="due_date" type="date" value="${o.due_date || ''}">`)}
      ${field('Описание', html`<textarea name="description" rows="4" maxlength="5000">${o.description || ''}</textarea>`, { cls: 'span-2' })}
      <fieldset class="span-2 items">
        <legend>Состав работ</legend>
        <div id="items">${(o.items.length ? o.items : [{}]).map(itemRow)}</div>
        <div class="items__footer">
          <button type="button" class="btn btn--sm" id="add-item">+ Добавить услугу</button>
          <span>Итого: <b id="total">0 ₽</b></span>
        </div>
      </fieldset>
      <div class="span-2 form__actions">
        <a class="btn btn--ghost" href="${isEdit ? `/orders/${id}` : '/orders'}" data-link>Отмена</a>
        <button class="btn btn--primary" type="submit">${isEdit ? 'Сохранить изменения' : 'Создать заявку'}</button>
      </div>
    </form>`);

  const form = el.querySelector('#order-form');
  const itemsBox = el.querySelector('#items');

  function recalc() {
    let total = 0;
    itemsBox.querySelectorAll('.item-row').forEach((row) => {
      const sid = row.querySelector('[name=service_id]').value;
      const qty = Number(row.querySelector('[name=quantity]').value) || 0;
      const sum = sid ? (priceOf[sid] || 0) * qty : 0;
      total += sum;
      row.querySelector('.item-row__sum').textContent = sid ? fmtMoney(sum) : '—';
    });
    el.querySelector('#total').textContent = fmtMoney(total);
  }

  el.querySelector('#add-item').addEventListener('click', () => {
    itemsBox.insertAdjacentHTML('beforeend', itemRow().value);
    recalc();
  });
  itemsBox.addEventListener('click', (e) => {
    if (e.target.closest('[data-remove]')) { e.target.closest('.item-row').remove(); recalc(); }
  });
  itemsBox.addEventListener('input', recalc);
  recalc();

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    clearFieldErrors(form);
    const data = formData(form);
    delete data.service_id; delete data.quantity;
    data.client_id = data.client_id ? Number(data.client_id) : null;
    data.assignee_id = data.assignee_id ? Number(data.assignee_id) : null;
    data.items = [...itemsBox.querySelectorAll('.item-row')]
      .map((row) => ({
        service_id: Number(row.querySelector('[name=service_id]').value),
        quantity: Number(row.querySelector('[name=quantity]').value),
      }))
      .filter((i) => i.service_id);
    const btn = form.querySelector('[type=submit]');
    btn.disabled = true;
    try {
      const saved = isEdit ? await api.put(`/orders/${id}`, data) : await api.post('/orders', data);
      toast(isEdit ? 'Изменения сохранены' : `Заявка ${saved.number} создана`);
      navigate(`/orders/${saved.id}`);
    } catch (err) {
      showFieldErrors(form, err.details || {});
      showError(err);
    } finally {
      btn.disabled = false;
    }
  });
}
