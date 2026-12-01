"""Сквозные (E2E) тесты в реальном браузере через Playwright.

Запускают сервер на свободном порту с отдельной БД, наполненной демо-данными.
Браузер: переменная CHROME_PATH или Chromium, установленный командой `playwright install chromium`.
"""
import os
import socket
import sys
import threading
from pathlib import Path

import pytest

pw = pytest.importorskip("playwright.sync_api")
expect = pw.expect
from werkzeug.serving import make_server  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from app import create_app  # noqa: E402
from app.config import TestConfig  # noqa: E402
from app.db import _connect, migrate  # noqa: E402
from app.security import login_limiter  # noqa: E402
from scripts.seed import seed  # noqa: E402

pytestmark = pytest.mark.e2e


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def base_url(tmp_path_factory):
    db_path = tmp_path_factory.mktemp("e2e") / "e2e.sqlite3"
    conn = _connect(str(db_path))
    migrate(conn)
    seed(conn)
    conn.close()

    class Cfg(TestConfig):
        DATABASE = str(db_path)

    app = create_app(Cfg)
    port = _free_port()
    server = make_server("127.0.0.1", port, app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{port}"
    server.shutdown()


@pytest.fixture(scope="module")
def browser():
    with pw.sync_playwright() as p:
        kwargs = {}
        if os.environ.get("CHROME_PATH"):
            kwargs["executable_path"] = os.environ["CHROME_PATH"]
        try:
            b = p.chromium.launch(**kwargs)
        except Exception as exc:  # браузер не установлен
            pytest.skip(f"Браузер недоступен: {exc}")
        yield b
        b.close()


@pytest.fixture()
def page(browser, base_url):
    login_limiter._attempts.clear()
    context = browser.new_context(base_url=base_url, locale="ru-RU", viewport={"width": 1366, "height": 860})
    pg = context.new_page()
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    yield pg
    context.close()
    assert not errors, f"Ошибки JavaScript: {errors}"


def login(page, email, password):
    page.goto("/login")
    page.fill("#login-form [name=email]", email)
    page.fill("#login-form [name=password]", password)
    page.click("#login-form [type=submit]")
    page.wait_for_selector(".kpis")


def test_guest_is_redirected_to_login(page):
    page.goto("/orders")
    page.wait_for_selector("#login-form")
    assert "/login" in page.url and "next=%2Forders" in page.url


def test_login_with_wrong_password_shows_error(page):
    page.goto("/login")
    page.fill("[name=email]", "admin@bizflow.local")
    page.fill("[name=password]", "wrong-pass1")
    page.click("[type=submit]")
    page.wait_for_selector(".toast--error")
    assert "Неверный e-mail или пароль" in page.inner_text(".toast--error")


def test_registration_flow(page):
    page.goto("/register")
    page.fill("[name=full_name]", "Тестов Тест Тестович")
    page.fill("[name=email]", "e2e.user@bizflow.local")
    page.fill("[name=password]", "short")
    page.click("[type=submit]")
    page.wait_for_selector(".field__error")       # клиент показывает ошибку валидации от сервера
    page.fill("[name=password]", "E2ePass123")
    page.click("[type=submit]")
    page.wait_for_selector(".kpis")
    assert "Сотрудник" in page.inner_text(".user-chip")
    assert page.locator(".menu__item", has_text="Пользователи").count() == 0


def test_spa_navigation_without_reload(page):
    login(page, "admin@bizflow.local", "Admin123")
    page.evaluate("window.__marker = 42")          # если страница перезагрузится — маркер пропадёт
    page.click(".menu__item >> text=Клиенты")
    page.wait_for_selector("#clients-table table")
    page.click(".menu__item >> text=Заявки")
    page.wait_for_selector("#orders-table table")
    assert page.evaluate("window.__marker") == 42
    page.go_back()
    page.wait_for_selector("#clients-table table")


def test_ajax_search_and_pagination(page):
    login(page, "manager@bizflow.local", "Manager123")
    page.goto("/orders")
    page.wait_for_selector("#orders-table table")
    assert "Всего: 60" in page.inner_text(".pager")
    page.click(".pager [data-page='2']")
    page.wait_for_selector(".pager .is-active >> text=2")
    page.fill("#filters [name=q]", "BF-2026-00007")
    expect(page.locator(".pager__info")).to_contain_text("Всего: 1")
    assert "q=BF-2026-00007" in page.url   # состояние фильтра сохраняется в адресной строке


def test_client_crud_via_modal(page):
    login(page, "manager@bizflow.local", "Manager123")
    page.goto("/clients")
    page.click("#add-client")
    page.fill(".modal [name=name]", "ООО «Е2Е Тест»")
    page.fill(".modal [name=inn]", "123")
    page.click(".modal [type=submit]")
    page.wait_for_selector(".modal .field__error")   # неверный ИНН
    page.fill(".modal [name=inn]", "5001234567")
    page.click(".modal [type=submit]")
    page.wait_for_selector(".modal", state="detached")
    page.fill("#filters [name=q]", "Е2Е")
    expect(page.locator(".pager__info")).to_contain_text("Всего: 1")
    page.click("[data-delete]")
    page.click(".modal .btn--danger")
    page.wait_for_selector(".empty")


def test_create_order_and_change_status(page):
    login(page, "manager@bizflow.local", "Manager123")
    page.goto("/orders/new")
    page.wait_for_selector("#order-form")
    page.fill("[name=title]", "E2E: настройка принтера")
    page.select_option("[name=client_id]", index=1)
    page.select_option("[name=assignee_id]", label="Иванов Игорь Петрович")
    page.select_option(".item-row [name=service_id]", index=1)
    page.fill(".item-row [name=quantity]", "3")
    page.click("#add-item")
    page.locator(".item-row [name=service_id]").nth(1).select_option(index=2)
    assert page.inner_text("#total") != "0 ₽"
    page.click("[type=submit]")
    page.wait_for_selector("#status-btns")
    assert "E2E: настройка принтера" in page.inner_text("h1")
    page.click("[data-status=in_progress]")
    page.wait_for_selector(".badge--in_progress")
    page.fill("#comment-form textarea", "Комментарий из E2E")
    page.click("#comment-form [type=submit]")
    page.wait_for_selector(".timeline__comment >> text=Комментарий из E2E")


def test_employee_restrictions(page):
    login(page, "ivanov@bizflow.local", "Employee123")
    assert page.locator(".menu__item", has_text="Пользователи").count() == 0
    page.goto("/orders")
    page.wait_for_selector("#orders-table")
    assert page.locator("text=+ Новая заявка").count() == 0
    page.goto("/users")
    page.wait_for_selector(".not-found")
    assert "403" in page.inner_text(".not-found h1")


def test_admin_panel_users(page):
    login(page, "admin@bizflow.local", "Admin123")
    page.goto("/users")
    page.wait_for_selector("#users-table table")
    page.select_option("#filters [name=role]", "manager")
    expect(page.locator("#users-table tbody tr")).to_have_count(2)


def test_xss_is_not_executed(page):
    login(page, "manager@bizflow.local", "Manager123")
    page.goto("/clients")
    page.click("#add-client")
    page.fill(".modal [name=name]", "<img src=x onerror=\"window.__xss=1\">")
    page.click(".modal [type=submit]")
    page.wait_for_selector(".modal", state="detached")
    page.fill("#filters [name=q]", "onerror")
    page.wait_for_selector("td >> text=<img src=x")
    assert page.evaluate("window.__xss") is None


def test_mobile_layout(browser, base_url):
    ctx = browser.new_context(base_url=base_url, viewport={"width": 390, "height": 844}, locale="ru-RU")
    pg = ctx.new_page()
    login(pg, "admin@bizflow.local", "Admin123")
    assert pg.evaluate("document.querySelector('.sidebar').getBoundingClientRect().right <= 0")
    pg.click("#burger")
    pg.wait_for_selector(".sidebar.is-open")
    pg.click(".menu__item >> text=Заявки")
    pg.wait_for_selector("#orders-table table")
    assert pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    ctx.close()
