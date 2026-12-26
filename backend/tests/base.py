import unittest

from app import create_app, db


class BaseTestCase(unittest.TestCase):
    """Базовый класс тестирования приложения."""

    @classmethod
    def setUpClass(cls):
        cls.app = create_app({
            'TESTING': True,
            'SQLALCHEMY_DATABASE_URI': 'sqlite:///:memory:',
            'SECRET_KEY': 'test-secret-key'
        })

    def setUp(self):
        self.client = self.app.test_client()

        with self.app.app_context():
            db.create_all()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()

    @classmethod
    def tearDownClass(cls):
        with cls.app.app_context():
            db.session.remove()
            db.engine.dispose()

    def create_author(self, **kwargs):
        """Создание тестового автора."""

        data = {
            'name': 'Пушкин А. С.',
            'country': 'Россия',
            'birth_year': 1799,
            'death_year': 1837
        }

        data.update(kwargs)

        response = self.client.post(
            '/api/authors/',
            json=data
        )

        self.assertEqual(
            response.status_code,
            201,
            response.get_data(as_text=True)
        )

        return response.get_json()

    def create_book(self, author_id, **kwargs):
        """Создание тестовой книги."""

        data = {
            'title': 'Евгений Онегин',
            'genre': 'Роман в стихах',
            'year': 1833,
            'page_count': 320,
            'circulation': 10000,
            'author_id': author_id
        }

        data.update(kwargs)

        response = self.client.post(
            '/api/books/',
            json=data
        )

        self.assertEqual(
            response.status_code,
            201,
            response.get_data(as_text=True)
        )

        return response.get_json()
