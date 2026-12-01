// Состояние авторизации клиента. Токен хранится в sessionStorage:
// он не отправляется автоматически с запросами (в отличие от cookie),
// поэтому атака CSRF невозможна, а после закрытия вкладки сессия завершается.
const KEY_TOKEN = 'bizflow.token';
const KEY_USER = 'bizflow.user';

function safeGet(key) {
  try { return sessionStorage.getItem(key); } catch { return null; }
}
function safeSet(key, value) {
  try {
    if (value === null) sessionStorage.removeItem(key);
    else sessionStorage.setItem(key, value);
  } catch { /* хранилище недоступно — работаем в памяти */ }
}

export const auth = {
  token: safeGet(KEY_TOKEN),
  user: JSON.parse(safeGet(KEY_USER) || 'null'),

  login(token, user) {
    this.token = token;
    this.user = user;
    safeSet(KEY_TOKEN, token);
    safeSet(KEY_USER, JSON.stringify(user));
  },
  setUser(user) {
    this.user = user;
    safeSet(KEY_USER, JSON.stringify(user));
  },
  logout() {
    this.token = null;
    this.user = null;
    safeSet(KEY_TOKEN, null);
    safeSet(KEY_USER, null);
  },
  get isAuthenticated() { return Boolean(this.token && this.user); },
  hasRole(...roles) { return Boolean(this.user && roles.includes(this.user.role)); },
};
