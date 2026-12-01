"""Снимки экранов ключевых сценариев для отчёта (docs/img/screens).

Запуск: python -m scripts.screenshots   (CHROME_PATH — путь к Chrome, если Chromium не установлен Playwright)
Сервер поднимается автоматически на временной БД с демо-данными.
"""
import os
import socket
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from playwright.sync_api import sync_playwright  # noqa: E402
from werkzeug.serving import make_server  # noqa: E402

from app import create_app  # noqa: E402
from app.config import TestConfig  # noqa: E402
from app.db import _connect, migrate  # noqa: E402
from scripts.seed import seed  # noqa: E402

OUT = ROOT / "docs" / "img" / "screens"


def start_server():
    db_path = Path(tempfile.mkdtemp()) / "shots.sqlite3"
    conn = _connect(str(db_path))
    migrate(conn)
    seed(conn)
    conn.close()

    class Cfg(TestConfig):
        DATABASE = str(db_path)

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = make_server("127.0.0.1", port, create_app(Cfg), threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{port}"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    server, base = start_server()
    with sync_playwright() as p:
        kw = {"executable_path": os.environ["CHROME_PATH"]} if os.environ.get("CHROME_PATH") else {}
        browser = p.chromium.launch(**kw)

        def ctx(width=1366, height=860, scale=1.5):
            c = browser.new_context(base_url=base, locale="ru-RU", timezone_id="Europe/Moscow",
                                    viewport={"width": width, "height": height}, device_scale_factor=scale)
            return c, c.new_page()

        def shot(page, name, full=False):
            page.wait_for_timeout(450)
            page.screenshot(path=str(OUT / f"{name}.png"), full_page=full)
            print("✓", name)

        def login(page, email, pwd):
            page.goto("/login")
            page.fill("[name=email]", email)
            page.fill("[name=password]", pwd)
            page.click("[type=submit]")
            page.wait_for_selector(".kpis")

        c, page = ctx()
        page.goto("/login"); page.wait_for_selector("#login-form")
        page.click(".demo summary"); shot(page, "01_login")
        page.goto("/register"); page.fill("[name=full_name]", "Новиков Артём")
        page.fill("[name=email]", "novikov@"); page.fill("[name=password]", "123")
        page.click("[type=submit]"); page.wait_for_selector(".field__error"); shot(page, "02_register_validation")

        login(page, "admin@bizflow.local", "Admin123")
        page.wait_for_timeout(3800)  # дождаться исчезновения уведомления
        shot(page, "03_dashboard_admin")
        page.goto("/orders"); page.wait_for_selector("#orders-table table"); shot(page, "04_orders_list")
        page.select_option("[name=status]", "in_progress"); page.fill("[name=q]", "принтер")
        page.wait_for_timeout(700); shot(page, "05_orders_filter")
        page.goto("/orders/new"); page.wait_for_selector("#order-form")
        page.fill("[name=title]", "Не печатает МФУ в отделе продаж")
        page.select_option("[name=client_id]", index=3)
        page.select_option("[name=assignee_id]", label="Иванов Игорь Петрович")
        page.select_option("[name=priority]", "high")
        page.fill("[name=due_date]", "2026-12-05")
        page.fill("textarea[name=description]", "МФУ HP выдаёт ошибку замятия бумаги. Нужен выезд.")
        page.select_option(".item-row [name=service_id]", index=9)
        page.click("#add-item"); page.locator(".item-row [name=service_id]").nth(1).select_option(index=4)
        page.click("#add-item"); page.locator(".item-row [name=service_id]").nth(2).select_option(index=2)
        page.locator(".item-row [name=quantity]").nth(2).fill("3")
        shot(page, "06_order_form", full=True)
        page.click("[type=submit]"); page.wait_for_selector("#status-btns")
        page.click("[data-status=in_progress]"); page.wait_for_selector(".badge--in_progress")
        page.fill("#comment-form textarea", "Связался с клиентом, выезд завтра в 10:00")
        page.click("#comment-form [type=submit]"); page.wait_for_selector(".timeline__comment")
        page.wait_for_timeout(3800); shot(page, "07_order_detail")
        page.goto("/clients"); page.wait_for_selector("#clients-table table"); shot(page, "08_clients_list")
        page.click("#add-client"); page.fill(".modal [name=name]", "ООО «Новый клиент»")
        page.fill(".modal [name=inn]", "12345"); page.fill(".modal [name=email]", "mail@")
        page.click(".modal [type=submit]"); page.wait_for_selector(".modal .field__error")
        shot(page, "09_client_modal_validation")
        page.keyboard.press("Escape")
        page.goto("/clients/2"); page.wait_for_selector(".props"); shot(page, "10_client_detail")
        page.goto("/services"); page.wait_for_selector("table"); shot(page, "11_services")
        page.goto("/users"); page.wait_for_selector("#users-table table"); shot(page, "12_users_admin")
        page.click("[data-edit='4']"); page.wait_for_selector(".modal"); shot(page, "13_user_edit_modal")
        page.keyboard.press("Escape")
        page.click("[data-delete='7']"); page.wait_for_selector(".modal .btn--danger"); shot(page, "14_confirm_delete")
        c.close()

        c, page = ctx()
        login(page, "ivanov@bizflow.local", "Employee123")
        page.wait_for_timeout(3800); shot(page, "15_dashboard_employee")
        page.goto("/users"); page.wait_for_selector(".not-found"); shot(page, "16_forbidden")
        c.close()

        c, page = ctx(390, 844, 2)
        login(page, "manager@bizflow.local", "Manager123")
        page.wait_for_timeout(3800); shot(page, "17_mobile_dashboard")
        page.click("#burger"); page.wait_for_selector(".sidebar.is-open"); shot(page, "18_mobile_menu")
        page.click(".menu__item >> text=Заявки"); page.wait_for_selector("#orders-table table")
        shot(page, "19_mobile_orders")
        c.close()
        browser.close()
    server.shutdown()


if __name__ == "__main__":
    main()
