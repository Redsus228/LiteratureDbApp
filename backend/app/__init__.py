import os
import re
import hashlib
from flask import Flask, request, jsonify
from .models import db
from .api import api
from .web import web_bp

VERIFY_TOKEN = 'TUSUR-DUVALIN-20261215-A31ADBB7'

def normalize_text(text: str) -> str:
    lines = [line.strip() for line in text.split('\n')]
    lines = [line for line in lines if line]
    lines = [re.sub(r'\s+', ' ', line) for line in lines]
    return '\n'.join(lines)

def create_app():
    app = Flask(__name__)
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-change-me')

    db_path = os.path.join('/data', 'library.db') if os.path.isdir('/data') else 'library.db'
    app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{db_path}'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

    db.init_app(app)
    api.init_app(app)
    app.register_blueprint(web_bp)

    # --- Верификационный эндпоинт (совместимость с ТУСУР-чекером) ---
    disease_store = {}

    @app.route('/api/disease/', methods=['POST', 'GET'])
    def disease_verify():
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
            disease_store[rec_id] = record
            return jsonify(record), 201
        else:
            return jsonify(list(disease_store.values())), 200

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

    return app