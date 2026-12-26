import unittest

from app import db
from app.models import Author, Book
from tests import BaseTestCase


class TestCRUD(BaseTestCase):
    """Проверка основных операций управления данными."""

    def test_create_author(self):
        """Создание автора."""

        author = self.create_author()

        self.assertIn('id', author)
        self.assertEqual(author['name'], 'Пушкин А. С.')
        self.assertEqual(author['country'], 'Россия')
        self.assertEqual(author['birth_year'], 1799)
        self.assertEqual(author['death_year'], 1837)
        self.assertFalse(author['is_deleted'])

    def test_create_book(self):
        """Создание книги."""

        author = self.create_author()
        book = self.create_book(author['id'])

        self.assertIn('id', book)
        self.assertEqual(book['title'], 'Евгений Онегин')
        self.assertEqual(book['year'], 1833)
        self.assertEqual(book['page_count'], 320)
        self.assertEqual(book['circulation'], 10000)
        self.assertEqual(book['author_id'], author['id'])
        self.assertEqual(book['author_name'], author['name'])
        self.assertFalse(book['is_deleted'])

    def test_get_author(self):
        """Получение автора по идентификатору."""

        author = self.create_author()

        response = self.client.get(
            f"/api/authors/{author['id']}"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), author)

    def test_get_book(self):
        """Получение книги по идентификатору."""

        author = self.create_author()
        book = self.create_book(author['id'])

        response = self.client.get(
            f"/api/books/{book['id']}"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), book)

    def test_get_lists(self):
        """Получение списков книг и авторов."""

        author = self.create_author()

        self.create_book(author['id'])

        self.create_book(
            author['id'],
            title='Пиковая дама'
        )

        expected = {
            '/api/books/': 2,
            '/api/authors/': 1
        }

        for url, count in expected.items():
            with self.subTest(url=url):
                response = self.client.get(url)

                self.assertEqual(response.status_code, 200)
                self.assertIsInstance(response.get_json(), list)
                self.assertEqual(len(response.get_json()), count)

    def test_empty_lists(self):
        """Получение данных из пустой базы."""

        for url in ('/api/books/', '/api/authors/'):
            with self.subTest(url=url):
                response = self.client.get(url)

                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.get_json(), [])

    def test_record_not_found(self):
        """Попытка получения несуществующей записи."""

        for url in ('/api/books/999', '/api/authors/999'):
            with self.subTest(url=url):
                response = self.client.get(url)

                self.assertEqual(response.status_code, 404)

    def test_update_author(self):
        """Изменение сведений об авторе."""

        author = self.create_author()

        data = {
            'name': 'Александр Сергеевич Пушкин',
            'country': 'Россия',
            'birth_year': 1799,
            'death_year': 1837
        }

        response = self.client.put(
            f"/api/authors/{author['id']}",
            json=data
        )

        self.assertEqual(response.status_code, 200)

        updated = response.get_json()

        self.assertEqual(updated['id'], author['id'])
        self.assertEqual(updated['name'], data['name'])

        response = self.client.get('/api/authors/')

        self.assertEqual(len(response.get_json()), 1)

    def test_update_book(self):
        """Изменение тиража книги."""

        author = self.create_author()
        book = self.create_book(author['id'])

        data = {
            'title': book['title'],
            'genre': book['genre'],
            'year': book['year'],
            'page_count': book['page_count'],
            'circulation': 20000,
            'author_id': author['id']
        }

        response = self.client.put(
            f"/api/books/{book['id']}",
            json=data
        )

        self.assertEqual(response.status_code, 200)

        updated = response.get_json()

        self.assertEqual(updated['id'], book['id'])
        self.assertEqual(updated['circulation'], 20000)
        self.assertEqual(updated['title'], book['title'])

        response = self.client.get('/api/books/')

        self.assertEqual(len(response.get_json()), 1)

    def test_update_author_name_in_book(self):
        """Изменение имени автора связанной книги."""

        author = self.create_author()
        book = self.create_book(author['id'])

        response = self.client.put(
            f"/api/authors/{author['id']}",
            json={
                'name': 'Александр Сергеевич Пушкин'
            }
        )

        self.assertEqual(response.status_code, 200)

        response = self.client.get(
            f"/api/books/{book['id']}"
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.get_json()['author_name'],
            'Александр Сергеевич Пушкин'
        )

    def test_put_full_update(self):
        """Проверка полного обновления посредством PUT."""

        author = self.create_author()
        book = self.create_book(author['id'])

        response = self.client.put(
            f"/api/books/{book['id']}",
            json={
                'title': 'Новое название',
                'author_id': author['id']
            }
        )

        self.assertEqual(response.status_code, 200)

        updated = response.get_json()

        self.assertEqual(updated['title'], 'Новое название')
        self.assertIsNone(updated['year'])
        self.assertIsNone(updated['genre'])
        self.assertIsNone(updated['page_count'])
        self.assertIsNone(updated['circulation'])

    def test_put_idempotency(self):
        """Проверка идемпотентности PUT."""

        author = self.create_author()
        book = self.create_book(author['id'])

        data = {
            'title': 'Евгений Онегин',
            'genre': 'Роман в стихах',
            'year': 1833,
            'page_count': 320,
            'circulation': 15000,
            'author_id': author['id']
        }

        url = f"/api/books/{book['id']}"

        first = self.client.put(url, json=data)
        second = self.client.put(url, json=data)

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)

        self.assertEqual(
            first.get_json(),
            second.get_json()
        )

        response = self.client.get('/api/books/')

        self.assertEqual(len(response.get_json()), 1)


class TestSoftDelete(BaseTestCase):
    """Проверка мягкого удаления и восстановления."""

    def test_delete_without_confirmation(self):
        """Удаление без подтверждения должно отклоняться."""

        author = self.create_author()
        book = self.create_book(author['id'])

        urls = [
            f"/api/books/{book['id']}",
            f"/api/authors/{author['id']}"
        ]

        for url in urls:
            with self.subTest(url=url):
                response = self.client.delete(url)

                self.assertEqual(response.status_code, 400)

                response = self.client.get(url)

                self.assertEqual(response.status_code, 200)
                self.assertFalse(response.get_json()['is_deleted'])

    def test_delete_false_confirmation(self):
        """Отрицательное подтверждение удаления."""

        author = self.create_author()
        book = self.create_book(author['id'])

        url = f"/api/books/{book['id']}"

        for value in ('false', '0', 'abc'):
            with self.subTest(confirm=value):
                response = self.client.delete(
                    url,
                    query_string={'confirm': value}
                )

                self.assertEqual(response.status_code, 400)

                response = self.client.get(url)

                self.assertEqual(response.status_code, 200)

    def test_soft_delete_book(self):
        """Мягкое удаление книги с подтверждением."""

        author = self.create_author()
        book = self.create_book(author['id'])

        url = f"/api/books/{book['id']}"

        response = self.client.delete(
            url,
            query_string={'confirm': 'true'}
        )

        self.assertEqual(response.status_code, 200)

        response = self.client.get(url)

        self.assertEqual(response.status_code, 404)

        response = self.client.get('/api/books/')

        self.assertEqual(response.get_json(), [])

        with self.app.app_context():
            saved_book = db.session.get(Book, book['id'])

            self.assertIsNotNone(saved_book)
            self.assertTrue(saved_book.is_deleted)
            self.assertEqual(saved_book.title, book['title'])

    def test_include_deleted(self):
        """Проверка включения архивных записей в выборку."""

        author = self.create_author()
        book = self.create_book(author['id'])

        self.client.delete(
            f"/api/books/{book['id']}?confirm=true"
        )

        cases = [
            ('true', 1),
            ('false', 0),
            ('1', 1),
            ('0', 0)
        ]

        for value, expected_count in cases:
            with self.subTest(include_deleted=value):
                response = self.client.get(
                    '/api/books/',
                    query_string={'include_deleted': value}
                )

                self.assertEqual(response.status_code, 200)
                self.assertEqual(
                    len(response.get_json()),
                    expected_count
                )

    def test_restore_book(self):
        """Восстановление удалённой книги."""

        author = self.create_author()
        book = self.create_book(author['id'])

        url = f"/api/books/{book['id']}"

        self.client.delete(f'{url}?confirm=true')

        response = self.client.post(f'{url}/restore')

        self.assertEqual(response.status_code, 200)

        restored = response.get_json()

        self.assertEqual(restored['id'], book['id'])
        self.assertFalse(restored['is_deleted'])
        self.assertEqual(restored, book)

        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)

    def test_delete_author_with_books(self):
        """Удаление автора вместе со связанными книгами."""

        author = self.create_author()

        first_book = self.create_book(author['id'])

        second_book = self.create_book(
            author['id'],
            title='Капитанская дочка'
        )

        response = self.client.delete(
            f"/api/authors/{author['id']}?confirm=true"
        )

        self.assertEqual(response.status_code, 200)

        with self.app.app_context():
            saved_author = db.session.get(Author, author['id'])

            self.assertIsNotNone(saved_author)
            self.assertTrue(saved_author.is_deleted)

            for book in (first_book, second_book):
                with self.subTest(book_id=book['id']):
                    saved_book = db.session.get(Book, book['id'])

                    self.assertIsNotNone(saved_book)
                    self.assertTrue(saved_book.is_deleted)

        response = self.client.get('/api/books/')
        self.assertEqual(response.get_json(), [])

    def test_restore_book_with_deleted_author(self):
        """Запрет восстановления книги удалённого автора."""

        author = self.create_author()
        book = self.create_book(author['id'])

        self.client.delete(
            f"/api/authors/{author['id']}?confirm=true"
        )

        response = self.client.post(
            f"/api/books/{book['id']}/restore"
        )

        self.assertEqual(response.status_code, 400)

        with self.app.app_context():
            saved_book = db.session.get(Book, book['id'])

            self.assertTrue(saved_book.is_deleted)

    def test_restore_author(self):
        """Раздельное восстановление автора и его книги."""

        author = self.create_author()
        book = self.create_book(author['id'])

        self.client.delete(
            f"/api/authors/{author['id']}?confirm=true"
        )

        response = self.client.post(
            f"/api/authors/{author['id']}/restore"
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.get_json()['is_deleted'])

        response = self.client.get(
            f"/api/books/{book['id']}"
        )

        self.assertEqual(response.status_code, 404)

        response = self.client.post(
            f"/api/books/{book['id']}/restore"
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.get_json()['is_deleted'])


if __name__ == '__main__':
    unittest.main()
