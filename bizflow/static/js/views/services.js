// Прайс-лист услуг. Изменение — только администратор.
import { api } from '../api.js';
import { auth } from '../store.js';
import { confirmDialog, field, fmtMoney, html, mount, openModal, showError, spinner, toast } from '../ui.js';

export async function servicesView(el) {
  const isAdmin = auth.hasRole('admin');
  mount(el, spinner());

  function edit(s, reload) {
    openModal({
      title: s ? 'Редактирование услуги' : 'Новая услуга',
      body: html`<div class="form">
        ${field('Наименование *', html`<input name="name" required maxlength="200" value="${s?.name || ''}">`)}
        <div class="form form--grid">
          ${field('Цена, ₽ *', html`<input name="price" type="number" min="0" step="0.01" required value="${s?.price ?? ''}">`)}
          ${field('Единица', html`<input name="unit" maxlength="20" value="${s?.unit || 'шт.'}">`)}
        </div>
        <label class="check"><input type="checkbox" name="is_active" ${!s || s.is_active ? 'checked' : ''}> Доступна для заказа</label>
      </div>`,
      onSubmit: async (data) => {
        if (s) await api.put(`/services/${s.id}`, data); else await api.post('/services', data);
        toast('Услуга сохранена');
        reload();
      },
    });
  }

  async function render() {
    const list = await api.get('/services');
    mount(el, html`
      <div class="page-head">
        <div><h1>Услуги</h1><p class="muted">Прайс-лист компании. Цена фиксируется в заявке на момент оформления.</p></div>
        ${isAdmin ? html`<button class="btn btn--primary" id="add">+ Добавить услугу</button>` : ''}
      </div>
      <div class="card card--flush"><div class="table-wrap"><table class="table">
        <thead><tr><th>Услуга</th><th>Ед.</th><th class="num">Цена</th><th>Статус</th>${isAdmin ? html`<th></th>` : ''}</tr></thead>
        <tbody>${list.map((s) => html`<tr class="${s.is_active ? '' : 'is-muted'}">
          <td data-label="Услуга">${s.name}</td><td data-label="Ед.">${s.unit}</td>
          <td data-label="Цена" class="num">${fmtMoney(s.price)}</td>
          <td data-label="Статус">${s.is_active ? 'Активна' : 'Отключена'}</td>
          ${isAdmin ? html`<td class="row-actions"><button class="btn btn--sm" data-edit="${s.id}">Изменить</button>
            <button class="btn btn--sm btn--danger-ghost" data-delete="${s.id}">Удалить</button></td>` : ''}
        </tr>`)}</tbody></table></div></div>`);
    el.querySelector('#add')?.addEventListener('click', () => edit(null, render));
    el.querySelector('tbody').addEventListener('click', async (e) => {
      const b = e.target.closest('button');
      if (!b) return;
      const s = list.find((x) => x.id === Number(b.dataset.edit || b.dataset.delete));
      if (b.dataset.edit) edit(s, render);
      if (b.dataset.delete && await confirmDialog(`Удалить услугу «${s.name}»?`)) {
        try { await api.del(`/services/${s.id}`); toast('Услуга удалена'); render(); } catch (err) { showError(err); }
      }
    });
  }
  await render();
}
