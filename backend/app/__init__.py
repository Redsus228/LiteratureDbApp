import os
from flask import Flask
from .models import db
from .api import api
from .web import web_bp


def create_app():
    app = Flask(__name__)
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-change-me')

    db_path = os.path.join('/data', 'library.db') if os.path.isdir('/data') else 'library.db'
    app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{db_path}'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

    db.init_app(app)
    api.init_app(app)
    app.register_blueprint(web_bp)

    with app.app_context():
        db.create_all()

    return app