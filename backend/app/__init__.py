import hashlib
import os
import re
import secrets

from flask import Flask, request
from sqlalchemy import event

from .api import api
from .models import db
from .web import web_bp

__all__ = [
    'create_app',
    'db',
    'VERIFY_TOKEN'
]

# Проверочный идентификатор лабораторной работы
VERIFY_TOKEN = 'TUSUR-DUVALIN-20261220-ECD5FD73'


def normalize_text(text: str) -> str:
    """Нормализация текста согласно заданию на верификацию."""

    lines = [line.strip() for line in text.split('\n')]
    lines = [line for line in lines if line]
    lines = [re.sub(r'\s+', ' ', line) for line in lines]

    return '\n'.join(lines)


def add_verify_hash(response):
    """Добавление проверочного заголовка к ответу API."""

    if (
            request.method == 'GET'
            and request.path.startswith('/api/')
            and response.status_code == 200
            and response.is_json
    ):
        body = response.get_data(as_text=True)

        if VERIFY_TOKEN in body:
            normalized = normalize_text(body)

            response.headers['X-Verify-Hash'] = (
                hashlib.sha256(
                    normalized.encode('utf-8')
                ).hexdigest()
            )

    return response


def configure_sqlite(connection, _):
    """Настройка внешних ключей и поиска по кириллице."""

    cursor = connection.cursor()

    try:
        cursor.execute('PRAGMA foreign_keys = ON')
    finally:
        cursor.close()

    connection.create_function(
        'casefold',
        1,
        lambda value: value.casefold() if value is not None else None,
        deterministic=True
    )


def create_app(test_config=None):
    """Создание и настройка Flask-приложения."""

    app = Flask(__name__)

    # Расположение базы данных
    if os.path.isdir('/data'):
        db_path = '/data/library_v2.db'
    else:
        db_path = 'library_v2.db'

    # Основные параметры приложения
    app.config.from_mapping(
        SECRET_KEY=os.environ.get('SECRET_KEY') or secrets.token_hex(32),
        SQLALCHEMY_DATABASE_URI=f'sqlite:///{db_path}',
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        RESTX_JSON={'ensure_ascii': False},
        RESTX_ERROR_404_HELP=False
    )

    # Отдельная конфигурация для автоматических тестов
    if test_config:
        app.config.update(test_config)

    # Сохранение кириллицы в JSON-ответах
    app.json.ensure_ascii = False

    # Подключение компонентов приложения
    db.init_app(app)
    api.init_app(app)
    app.register_blueprint(web_bp)

    # Регистрация обработчика верификации
    app.after_request(add_verify_hash)

    # Инициализация базы данных
    with app.app_context():
        if db.engine.dialect.name == 'sqlite':
            event.listen(
                db.engine,
                'connect',
                configure_sqlite
            )

        db.create_all()

    return app
