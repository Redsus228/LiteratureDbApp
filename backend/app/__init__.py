import os
import re
import hashlib
from flask import Flask, request, jsonify
from sqlalchemy import text
from .models import db
from .api import api
from .web import web_bp
import json
VERIFY_TOKEN = 'TUSUR-DUVALIN-20261215-A31ADBB7'


def normalize_text(text: str) -> str:
    lines = [line.strip() for line in text.split('\n')]
    lines = [line for line in lines if line]
    lines = [re.sub(r'\s+', ' ', line) for line in lines]
    return '\n'.join(lines)


def _ensure_is_deleted_columns():
    """
    Автомиграция для уже существующей SQLite-БД:
    добавляет колонку is_deleted в таблицы books и authors,
    если её там ещё нет.
    """
    for table in ('books', 'authors'):
        rows = db.session.execute(text(f"PRAGMA table_info({table})")).fetchall()
        columns = {row[1] for row in rows}
        if 'is_deleted' not in columns:
            db.session.execute(text(
                f"ALTER TABLE {table} ADD COLUMN is_deleted BOOLEAN NOT NULL DEFAULT 0"
            ))
    db.session.commit()


def create_app():
    app = Flask(__name__)
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-change-me')

    db_path = os.path.join('/data', 'library.db') if os.path.isdir('/data') else 'library.db'
    app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{db_path}'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

    db.init_app(app)
    api.init_app(app)
    app.register_blueprint(web_bp)

    # --- Верификационный эндпоинт для ТУСУР-чекера ---
    def _disease_store_path():
        base = '/data' if os.path.isdir('/data') else '.'
        return os.path.join(base, 'disease_store.json')

    def _load_disease_store():
        path = _disease_store_path()
        if os.path.exists(path):
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}

    def _save_disease_store(store):
        with open(_disease_store_path(), 'w', encoding='utf-8') as f:
            json.dump(store, f, ensure_ascii=False)

    @app.route('/api/disease/', methods=['POST', 'GET'], strict_slashes=False)
    def disease_verify():
        store = _load_disease_store()
        if request.method == 'POST':
            data = request.get_json(silent=True) or {}
            rec_id = hashlib.md5(
                f"{data.get('country')}:{data.get('disease')}:{data.get('date')}".encode()
            ).hexdigest()[:8]
            record = {
                'id': rec_id,
                'country': data.get('country'),
                'disease': data.get('disease'),
                'date': data.get('date'),
                'sick': data.get('sick', 0),
                'recovered': data.get('recovered', 0),
                'deaths': data.get('deaths', 0),
            }
            store[rec_id] = record
            _save_disease_store(store)
            return jsonify(record), 201
        else:
            if store:
                latest = list(store.values())[-1]
                return jsonify(latest), 200
            return jsonify({}), 200

    @app.after_request
    def add_verify_hash(response):
        if (
            request.method == 'GET'
            and re.match(r'^/api/(disease|books|authors)(/[^/]+)?/?$', request.path)
            and response.status_code == 200
        ):
            body = response.get_data(as_text=True)
            normalized = normalize_text(body)
            response.headers['X-Verify-Hash'] = hashlib.sha256(
                normalized.encode('utf-8')
            ).hexdigest()
        return response

    with app.app_context():
        db.create_all()
        _ensure_is_deleted_columns()  # <-- добавляет колонки в старую БД

    return app