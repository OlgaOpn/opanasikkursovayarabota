"""Фабрика Flask-приложения BizFlow."""
from flask import Flask, abort, send_from_directory

from . import db
from .config import BASE_DIR, Config
from .errors import register_error_handlers
from .security import apply_security_headers


def create_app(config_object=Config) -> Flask:
    app = Flask(__name__, static_folder=str(BASE_DIR / "static"), static_url_path="/static")
    app.config.from_object(config_object)
    app.json.ensure_ascii = False
    app.json.sort_keys = False

    db.init_app(app)
    register_error_handlers(app)
    app.after_request(apply_security_headers)

    from .api import auth, clients, orders, services, stats, users
    for module in (auth, users, clients, services, orders, stats):
        app.register_blueprint(module.bp)

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    @app.get("/api/docs/openapi.yaml")
    def openapi_spec():
        return send_from_directory(BASE_DIR / "docs", "openapi.yaml", mimetype="text/yaml")

    # SPA: любой не-API маршрут отдаёт index.html, дальше маршрутизирует клиент
    @app.get("/")
    @app.get("/<path:_path>")
    def spa(_path: str = ""):
        if _path.startswith("api/"):
            abort(404, description="Ресурс API не найден")
        return send_from_directory(app.static_folder, "index.html")

    return app
