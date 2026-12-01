-- 002_indexes.sql — индексы под частые запросы (фильтрация, поиск, сортировка)

CREATE INDEX idx_users_role        ON users(role_id);
CREATE INDEX idx_clients_name      ON clients(name COLLATE NOCASE);
CREATE INDEX idx_orders_status     ON orders(status);
CREATE INDEX idx_orders_assignee   ON orders(assignee_id);
CREATE INDEX idx_orders_client     ON orders(client_id);
CREATE INDEX idx_orders_created_at ON orders(created_at DESC);
CREATE INDEX idx_order_items_order ON order_items(order_id);
CREATE INDEX idx_history_order     ON order_history(order_id, created_at);

-- Автоматическое обновление updated_at при изменении заявки
CREATE TRIGGER trg_orders_updated_at
AFTER UPDATE ON orders
FOR EACH ROW
WHEN NEW.updated_at = OLD.updated_at
BEGIN
    UPDATE orders SET updated_at = datetime('now') WHERE id = NEW.id;
END;
