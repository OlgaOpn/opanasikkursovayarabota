"""Единый формат ошибок API: {"error": {"code": ..., "message": ..., "details": ...}}"""
import sqlite3

from flask import jsonify
from werkzeug.exceptions import HTTPException


class ApiError(Exception):
    def __init__(self, status: int, message: str, code: str = "error", details=None):
        super().__init__(message)
        self.status = status
        self.message = message
        self.code = code
        self.details = details


class ValidationError(ApiError):
    def __init__(self, details: dict):
        super().__init__(422, "Ошибка валидации данных", "validation_error", details)


def _payload(code, message, details=None):
    body = {"error": {"code": code, "message": message}}
    if details:
        body["error"]["details"] = details
    return body


def register_error_handlers(app) -> None:
    @app.errorhandler(ApiError)
    def handle_api_error(err: ApiError):
        return jsonify(_payload(err.code, err.message, err.details)), err.status

    @app.errorhandler(sqlite3.IntegrityError)
    def handle_integrity(err):
        msg = str(err)
        if "UNIQUE" in msg:
            return jsonify(_payload("conflict", "Запись с такими данными уже существует")), 409
        if "FOREIGN KEY" in msg:
            return jsonify(_payload("conflict", "Операция нарушает связи между данными")), 409
        return jsonify(_payload("integrity_error", "Нарушено ограничение целостности БД")), 422

    @app.errorhandler(HTTPException)
    def handle_http(err: HTTPException):
        return jsonify(_payload(err.name.lower().replace(" ", "_"), err.description)), err.code
