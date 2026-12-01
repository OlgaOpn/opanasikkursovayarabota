// Главная страница: ключевые показатели, график заявок, последние заявки.
import { api } from '../api.js';
import { auth } from '../store.js';
import { emptyState, fmtDate, fmtMoney, html, mount, priorityBadge, spinner, STATUS, statusBadge } from '../ui.js';

export async function dashboardView(el) {
  mount(el, spinner());
  const d = await api.get('/stats/dashboard');
  const s = d.by_status;
  const active = (s.new || 0) + (s.in_progress || 0) + (s.waiting || 0);
  const isEmployee = auth.hasRole('employee');

  // 14 последних дней, включая дни без заявок
  const days = [];
  const map = Object.fromEntries(d.per_day.map((x) => [x.day, x.cnt]));
  for (let i = 13; i >= 0; i -= 1) {
    const dt = new Date(Date.now() - i * 864e5).toISOString().slice(0, 10);
    days.push({ day: dt, cnt: map[dt] || 0 });
  }
  const max = Math.max(1, ...days.map((x) => x.cnt));

  mount(el, html`
    <div class="page-head">
      <div><h1>Добрый день, ${auth.user.full_name.split(' ')[1] || auth.user.full_name}!</h1>
      <p class="muted">${isEmployee ? 'Ваши заявки и задачи' : 'Сводка по работе компании'}</p></div>
      ${auth.hasRole('admin', 'manager') ? html`<a class="btn btn--primary" href="/orders/new" data-link>+ Новая заявка</a>` : ''}
    </div>
    <section class="kpis">
      <a class="kpi" href="/orders" data-link><span class="kpi__label">Всего заявок</span><b class="kpi__value">${d.total}</b></a>
      <a class="kpi" href="/orders?status=in_progress" data-link><span class="kpi__label">В работе</span><b class="kpi__value">${active}</b>
        <span class="kpi__sub">новых: ${s.new || 0}, ожидают: ${s.waiting || 0}</span></a>
      <a class="kpi kpi--warn" href="/orders?overdue=1" data-link><span class="kpi__label">Просрочено</span><b class="kpi__value">${d.overdue}</b></a>
      <div class="kpi kpi--ok"><span class="kpi__label">Выручка за месяц</span><b class="kpi__value">${fmtMoney(d.revenue_month)}</b>
        <span class="kpi__sub">по выполненным заявкам</span></div>
    </section>
    <section class="grid-2">
      <div class="card">
        <h2 class="card__title">Новые заявки за 14 дней</h2>
        <div class="bars" role="img" aria-label="Количество заявок по дням">
          ${days.map((x) => html`<div class="bars__col" title="${fmtDate(x.day)}: ${x.cnt}">
            <span class="bars__val">${x.cnt || ''}</span>
            <span class="bars__bar" data-h="${Math.round((x.cnt / max) * 100)}"></span>
            <span class="bars__label">${x.day.slice(8)}</span></div>`)}
        </div>
      </div>
      <div class="card">
        <h2 class="card__title">Заявки по статусам</h2>
        <ul class="status-list">
          ${Object.keys(STATUS).map((k) => html`<li>${statusBadge(k)}
            <span class="status-list__track"><span class="status-list__fill status-list__fill--${k}" data-w="${d.total ? Math.round(((s[k] || 0) / d.total) * 100) : 0}"></span></span>
            <b>${s[k] || 0}</b></li>`)}
        </ul>
      </div>
    </section>
    <section class="grid-2">
      <div class="card">
        <h2 class="card__title">Последние заявки</h2>
        ${d.recent.length ? html`<ul class="list">${d.recent.map((o) => html`
          <li><a href="/orders/${o.id}" data-link><b>${o.number}</b> ${o.title}</a>
          <span class="list__meta">${statusBadge(o.status)} ${priorityBadge(o.priority)}</span></li>`)}</ul>`
          : emptyState('Заявок пока нет')}
      </div>
      <div class="card">
        <h2 class="card__title">Крупнейшие клиенты</h2>
        ${d.top_clients.length ? html`<table class="table table--compact"><tbody>${d.top_clients.map((c) => html`
          <tr><td><a href="/clients/${c.id}" data-link>${c.name}</a></td><td class="num">${c.orders} зав.</td>
          <td class="num">${fmtMoney(c.amount)}</td></tr>`)}</tbody></table>` : emptyState('Нет данных')}
      </div>
    </section>`);

  // Высоты и ширины задаются через CSSOM (совместимо с политикой CSP без inline-стилей)
  el.querySelectorAll('[data-h]').forEach((b) => { b.style.height = `${Math.max(2, b.dataset.h)}%`; });
  el.querySelectorAll('[data-w]').forEach((b) => { b.style.width = `${b.dataset.w}%`; });
}
