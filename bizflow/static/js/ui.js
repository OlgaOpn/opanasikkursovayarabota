// Общие UI-утилиты: безопасная шаблонизация, уведомления, модальные окна, пагинация.

// ---------- Защита от XSS ----------
// Все подставляемые значения экранируются. Неэкранированный HTML возможен
// только через явный вызов raw() для заведомо безопасной разметки.
class Raw { constructor(v) { this.value = v; } }
export const raw = (v) => new Raw(v);

export function escapeHtml(value) {
  return String(value ?? '')
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

function render(value) {
  if (value instanceof Raw) return value.value;
  if (Array.isArray(value)) return value.map(render).join('');
  if (value === false || value === null || value === undefined) return '';
  return escapeHtml(value);
}

export function html(strings, ...values) {
  return raw(strings.reduce((acc, s, i) => acc + s + (i < values.length ? render(values[i]) : ''), ''));
}

export function mount(el, template) {
  el.innerHTML = template instanceof Raw ? template.value : escapeHtml(template);
}

// ---------- Справочники и форматирование ----------
export const STATUS = {
  new: 'Новая', in_progress: 'В работе', waiting: 'Ожидание', done: 'Выполнена', cancelled: 'Отменена',
};
export const PRIORITY = { low: 'Низкий', normal: 'Обычный', high: 'Высокий', urgent: 'Срочный' };
export const ROLES = { admin: 'Администратор', manager: 'Менеджер', employee: 'Сотрудник' };
export const ACTIONS = {
  created: 'Заявка создана', updated: 'Данные изменены', status_changed: 'Смена статуса', comment: 'Комментарий',
};

const money = new Intl.NumberFormat('ru-RU', { style: 'currency', currency: 'RUB', maximumFractionDigits: 0 });
export const fmtMoney = (v) => money.format(v || 0);

// Время хранится на сервере в UTC — переводим в локальное
function parseUtc(value) {
  if (!value) return null;
  return new Date(value.includes('T') || value.length <= 10 ? value : value.replace(' ', 'T') + 'Z');
}
export function fmtDate(value) {
  const d = parseUtc(value);
  return d ? d.toLocaleDateString('ru-RU') : '—';
}
export function fmtDateTime(value) {
  const d = parseUtc(value);
  return d ? d.toLocaleString('ru-RU', { dateStyle: 'short', timeStyle: 'short' }) : '—';
}

export const statusBadge = (s) => html`<span class="badge badge--${s}">${STATUS[s] || s}</span>`;
export const priorityBadge = (p) => html`<span class="prio prio--${p}">${PRIORITY[p] || p}</span>`;

export function isOverdue(order) {
  return order.due_date && !['done', 'cancelled'].includes(order.status)
    && order.due_date < new Date().toISOString().slice(0, 10);
}

// ---------- Уведомления ----------
export function toast(message, type = 'success') {
  const box = document.getElementById('toasts');
  const el = document.createElement('div');
  el.className = `toast toast--${type}`;
  el.setAttribute('role', type === 'error' ? 'alert' : 'status');
  el.textContent = message;
  box.appendChild(el);
  setTimeout(() => el.classList.add('toast--hide'), 3200);
  setTimeout(() => el.remove(), 3600);
}

export function showError(err) {
  if (err?.name === 'AbortError') return;
  toast(err?.message || 'Произошла ошибка', 'error');
}

// ---------- Модальные окна ----------
export function openModal({ title, body, submitText = 'Сохранить', onSubmit, wide = false }) {
  const root = document.getElementById('modal-root');
  const wrap = document.createElement('div');
  wrap.className = 'modal-backdrop';
  mount(wrap, html`
    <div class="modal ${wide ? 'modal--wide' : ''}" role="dialog" aria-modal="true" aria-labelledby="modal-title">
      <form class="modal__form" novalidate>
        <header class="modal__header">
          <h2 id="modal-title">${title}</h2>
          <button type="button" class="icon-btn" data-close aria-label="Закрыть">✕</button>
        </header>
        <div class="modal__body">${body}</div>
        <footer class="modal__footer">
          <button type="button" class="btn btn--ghost" data-close>Отмена</button>
          <button type="submit" class="btn btn--primary">${submitText}</button>
        </footer>
      </form>
    </div>`);
  root.appendChild(wrap);
  const form = wrap.querySelector('form');
  const close = () => { wrap.remove(); document.removeEventListener('keydown', onKey); };
  const onKey = (e) => { if (e.key === 'Escape') close(); };
  document.addEventListener('keydown', onKey);
  wrap.addEventListener('click', (e) => { if (e.target === wrap || e.target.closest('[data-close]')) close(); });
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const btn = form.querySelector('[type=submit]');
    clearFieldErrors(form);
    btn.disabled = true;
    try {
      const done = await onSubmit(formData(form), form);
      if (done !== false) close();
    } catch (err) {
      if (err.details && Object.keys(err.details).length) showFieldErrors(form, err.details);
      showError(err);
    } finally {
      btn.disabled = false;
    }
  });
  setTimeout(() => form.querySelector('input, select, textarea')?.focus(), 30);
  return { form, close };
}

export function confirmDialog(message, { okText = 'Удалить' } = {}) {
  return new Promise((resolve) => {
    let answered = false;
    const { form } = openModal({
      title: 'Подтверждение',
      body: html`<p>${message}</p>`,
      submitText: okText,
      onSubmit: () => { answered = true; resolve(true); },
    });
    form.querySelector('[type=submit]').classList.replace('btn--primary', 'btn--danger');
    const observer = new MutationObserver(() => {
      if (!document.body.contains(form)) { observer.disconnect(); if (!answered) resolve(false); }
    });
    observer.observe(document.getElementById('modal-root'), { childList: true });
  });
}

// ---------- Формы ----------
export function formData(form) {
  const data = {};
  for (const el of form.elements) {
    if (!el.name || el.disabled) continue;
    if (el.type === 'checkbox') data[el.name] = el.checked;
    else if (el.type === 'number') data[el.name] = el.value === '' ? null : Number(el.value);
    else data[el.name] = el.value.trim() === '' ? null : el.value.trim();
  }
  return data;
}

export function clearFieldErrors(form) {
  form.querySelectorAll('.field__error').forEach((e) => e.remove());
  form.querySelectorAll('.is-invalid').forEach((e) => e.classList.remove('is-invalid'));
}

export function showFieldErrors(form, details) {
  for (const [name, message] of Object.entries(details)) {
    const input = form.elements[name];
    const text = typeof message === 'string' ? message : Object.values(message).join('; ');
    if (!input || !input.closest) continue;
    input.classList.add('is-invalid');
    const err = document.createElement('div');
    err.className = 'field__error';
    err.textContent = text;
    input.closest('.field')?.appendChild(err);
  }
}

export function field(label, control, { hint = '', cls = '' } = {}) {
  return html`<label class="field ${cls}"><span class="field__label">${label}</span>${control}${
    hint ? html`<span class="field__hint">${hint}</span>` : ''}</label>`;
}

export function options(map, selected, { empty = null } = {}) {
  const list = Array.isArray(map) ? map : Object.entries(map);
  return html`${empty !== null ? html`<option value="">${empty}</option>` : ''}${list.map(([v, l]) =>
    html`<option value="${v}" ${String(v) === String(selected ?? '') ? raw('selected') : ''}>${l}</option>`)}`;
}

// ---------- Пагинация ----------
export function pagination({ page, pages, total }) {
  if (pages <= 1) return html`<div class="pager"><span class="pager__info">Всего: ${total}</span></div>`;
  const nums = [];
  for (let p = 1; p <= pages; p += 1) {
    if (p === 1 || p === pages || Math.abs(p - page) <= 1) nums.push(p);
    else if (nums[nums.length - 1] !== '…') nums.push('…');
  }
  return html`<nav class="pager" aria-label="Страницы">
    <span class="pager__info">Всего: ${total}</span>
    <button class="btn btn--sm" data-page="${page - 1}" ${page <= 1 ? raw('disabled') : ''}>‹</button>
    ${nums.map((n) => (n === '…' ? html`<span class="pager__gap">…</span>`
      : html`<button class="btn btn--sm ${n === page ? 'is-active' : ''}" data-page="${n}">${n}</button>`))}
    <button class="btn btn--sm" data-page="${page + 1}" ${page >= pages ? raw('disabled') : ''}>›</button>
  </nav>`;
}

export function debounce(fn, ms = 300) {
  let t;
  return (...args) => { clearTimeout(t); t = setTimeout(() => fn(...args), ms); };
}

export const spinner = () => html`<div class="loader" aria-label="Загрузка"><span></span></div>`;
export const emptyState = (text) => html`<div class="empty">${text}</div>`;
