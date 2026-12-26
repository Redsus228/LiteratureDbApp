import hashlib
import re
import unittest

from app import VERIFY_TOKEN
from tests import BaseTestCase


class TestSorting(BaseTestCase):
    """Проверка сортировки записей."""

    def setUp(self):
        super().setUp()

        self.author1 = self.create_author(
            name='Пушкин А. С.',
            country='Россия',
            birth_year=1799,
            death_year=1837
        )

        self.author2 = self.create_author(
            name='Дюма А.',
            country='Франция',
            birth_year=1802,
            death_year=1870
        )

        self.book1 = self.create_book(
            self.author1['id'],
            title='Евгений Онегин',
            genre='Роман в стихах',
            year=1833,
            page_count=320,
            circulation=10000
        )

        self.book2 = self.create_book(
            self.author2['id'],
            title='Граф Монте-Кристо',
            genre='Роман',
            year=1844,
            page_count=1280,
            circulation=15000
        )

        self.book3 = self.create_book(
            self.author1['id'],
            title='Капитанская дочка',
            genre='Повесть',
            year=1836,
            page_count=240,
            circulation=8000
        )

    def check_sorting(self, url, fields):
        """Проверка сортировки в обоих направлениях."""

        for field in fields:
            for direction in ('', '-'):
                with self.subTest(field=field, direction=direction):
                    response = self.client.get(
                        url,
                        query_string={
                            'sort': direction + field,
                            'include_deleted': 'true'
                        }
                    )

                    self.assertEqual(response.status_code, 200)

                    records = response.get_json()

                    if url == '/api/books/':
                        expected_ids = [
                            self.book1['id'],
                            self.book2['id'],
                            self.book3['id']
                        ]
                    else:
                        expected_ids = [
                            self.author1['id'],
                            self.author2['id']
                        ]

                    self.assertCountEqual(
                        [record['id'] for record in records],
                        expected_ids
                    )

                    key = 'author_name' if field == 'author' else field

                    values = [record[key] for record in records]

                    normalized = [
                        value.casefold()
                        if isinstance(value, str)
                        else value
                        for value in values
                    ]

                    expected = sorted(
                        normalized,
                        reverse=(direction == '-')
                    )

                    self.assertEqual(normalized, expected)

    def test_book_sorting(self):
        """Сортировка книг по всем полям."""

        response = self.client.delete(
            f"/api/books/{self.book1['id']}?confirm=true"
        )

        self.assertEqual(response.status_code, 200)

        fields = [
            'id',
            'title',
            'genre',
            'year',
            'page_count',
            'circulation',
            'author_id',
            'is_deleted',
            'author'
        ]

        self.check_sorting('/api/books/', fields)

    def test_author_sorting(self):
        """Сортировка авторов по всем полям."""

        response = self.client.delete(
            f"/api/authors/{self.author1['id']}?confirm=true"
        )

        self.assertEqual(response.status_code, 200)

        fields = [
            'id',
            'name',
            'country',
            'birth_year',
            'death_year',
            'is_deleted'
        ]

        self.check_sorting('/api/authors/', fields)

    def test_invalid_sort_field(self):
        """Передача несуществующего поля сортировки."""

        for url in ('/api/books/', '/api/authors/'):
            with self.subTest(url=url):
                response = self.client.get(
                    url,
                    query_string={'sort': 'unknown_field'}
                )

                self.assertEqual(response.status_code, 400)


class TestSearchAndFilter(BaseTestCase):
    """Проверка поиска и фильтрации записей."""

    def setUp(self):
        super().setUp()

        self.author1 = self.create_author()

        self.author2 = self.create_author(
            name='Толстой Л. Н.',
            birth_year=1828,
            death_year=1910
        )

        self.create_book(
            self.author1['id'],
            title='Евгений Онегин',
            year=1833
        )

        self.create_book(
            self.author1['id'],
            title='Капитанская дочка',
            year=1836
        )

        self.create_book(
            self.author2['id'],
            title='Война и мир',
            year=1869
        )

    def test_search_ignore_case(self):
        """Регистронезависимый поиск по кириллице."""

        for query in ('мир', 'МИР', 'Мир', 'мИр'):
            with self.subTest(query=query):
                response = self.client.get(
                    '/api/books/',
                    query_string={'q': query}
                )

                self.assertEqual(response.status_code, 200)

                books = response.get_json()

                self.assertEqual(len(books), 1)
                self.assertEqual(books[0]['title'], 'Война и мир')

    def test_search_not_found(self):
        """Поиск отсутствующего произведения."""

        response = self.client.get(
            '/api/books/',
            query_string={'q': 'Несуществующая книга'}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), [])

    def test_filter_by_author(self):
        """Фильтрация произведений по автору."""

        response = self.client.get(
            '/api/books/',
            query_string={'author_id': self.author1['id']}
        )

        self.assertEqual(response.status_code, 200)

        books = response.get_json()

        self.assertEqual(len(books), 2)

        for book in books:
            self.assertEqual(
                book['author_id'],
                self.author1['id']
            )

    def test_filter_and_sort(self):
        """Совместное применение фильтрации и сортировки."""

        response = self.client.get(
            '/api/books/',
            query_string={
                'author_id': self.author1['id'],
                'sort': '-year'
            }
        )

        self.assertEqual(response.status_code, 200)

        books = response.get_json()

        years = [book['year'] for book in books]

        self.assertEqual(years, [1836, 1833])

    def test_search_and_filter(self):
        """Совместное применение поиска и фильтрации."""

        response = self.client.get(
            '/api/books/',
            query_string={
                'q': 'Онегин',
                'author_id': self.author2['id']
            }
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), [])


class TestStatistics(BaseTestCase):
    """Проверка вычисления статистических показателей."""

    def test_book_statistics(self):
        """Проверка MIN, MAX и AVG для книг."""

        author = self.create_author()

        self.create_book(
            author['id'],
            title='Книга 1',
            year=2000,
            page_count=100,
            circulation=1000
        )

        self.create_book(
            author['id'],
            title='Книга 2',
            year=2010,
            page_count=200,
            circulation=2000
        )

        self.create_book(
            author['id'],
            title='Книга 3',
            year=2020,
            page_count=300,
            circulation=3000
        )

        response = self.client.get('/api/books/stats')

        self.assertEqual(response.status_code, 200)

        stats = response.get_json()

        self.assertEqual(stats['count'], 3)

        expected = {
            'id': (1, 3, 2.0),
            'year': (2000, 2020, 2010.0),
            'page_count': (100, 300, 200.0),
            'circulation': (1000, 3000, 2000.0),
            'author_id': (1, 1, 1.0)
        }

        for field, values in expected.items():
            with self.subTest(field=field):
                self.assertIn(field, stats)

                self.assertEqual(stats[field]['min'], values[0])
                self.assertEqual(stats[field]['max'], values[1])

                self.assertAlmostEqual(
                    stats[field]['avg'],
                    values[2]
                )

    def test_author_statistics(self):
        """Проверка MIN, MAX и AVG для авторов."""

        self.create_author(
            name='Автор 1',
            birth_year=1800,
            death_year=1850
        )

        self.create_author(
            name='Автор 2',
            birth_year=1820,
            death_year=1880
        )

        response = self.client.get('/api/authors/stats')

        self.assertEqual(response.status_code, 200)

        stats = response.get_json()

        self.assertEqual(stats['count'], 2)

        expected = {
            'id': (1, 2, 1.5),
            'birth_year': (1800, 1820, 1810.0),
            'death_year': (1850, 1880, 1865.0)
        }

        for field, values in expected.items():
            with self.subTest(field=field):
                self.assertEqual(stats[field]['min'], values[0])
                self.assertEqual(stats[field]['max'], values[1])

                self.assertAlmostEqual(
                    stats[field]['avg'],
                    values[2]
                )

    def test_empty_statistics(self):
        """Статистика при отсутствии записей."""

        for url in ('/api/books/stats', '/api/authors/stats'):

            with self.subTest(url=url):

                response = self.client.get(url)

                self.assertEqual(response.status_code, 200)

                stats = response.get_json()

                self.assertEqual(stats['count'], 0)

                for field, values in stats.items():

                    if field == 'count':
                        continue

                    self.assertIsNone(values['min'])
                    self.assertIsNone(values['max'])
                    self.assertIsNone(values['avg'])

    def test_statistics_ignore_deleted(self):
        """Исключение удалённых записей из статистики."""

        author = self.create_author()

        self.create_book(
            author['id'],
            page_count=100
        )

        deleted_book = self.create_book(
            author['id'],
            page_count=900
        )

        response = self.client.delete(
            f"/api/books/{deleted_book['id']}?confirm=true"
        )

        self.assertEqual(response.status_code, 200)

        response = self.client.get('/api/books/stats')

        self.assertEqual(response.status_code, 200)

        stats = response.get_json()

        self.assertEqual(stats['count'], 1)
        self.assertEqual(stats['page_count']['min'], 100)
        self.assertEqual(stats['page_count']['max'], 100)
        self.assertEqual(stats['page_count']['avg'], 100.0)

    def test_statistics_ignore_null(self):
        """Исключение NULL из агрегатных вычислений."""

        author = self.create_author()

        self.create_book(
            author['id'],
            page_count=200
        )

        response = self.client.post(
            '/api/books/',
            json={
                'title': 'Книга без количества страниц',
                'author_id': author['id']
            }
        )

        self.assertEqual(response.status_code, 201)

        response = self.client.get('/api/books/stats')

        self.assertEqual(response.status_code, 200)

        stats = response.get_json()

        self.assertEqual(stats['count'], 2)
        self.assertEqual(stats['page_count']['avg'], 200.0)


class TestValidation(BaseTestCase):
    """Проверка обработки некорректных данных."""

    def test_invalid_book_data(self):
        """Проверка некорректных параметров книги."""

        author = self.create_author()

        cases = [
            {},
            {'title': 'Книга'},
            {'author_id': author['id']},
            {'title': '', 'author_id': author['id']},
            {'title': '   ', 'author_id': author['id']},
            {'title': 'Книга', 'author_id': 999},
            {
                'title': 'Книга',
                'author_id': author['id'],
                'year': -100
            },
            {
                'title': 'Книга',
                'author_id': author['id'],
                'page_count': 0
            },
            {
                'title': 'Книга',
                'author_id': author['id'],
                'circulation': -1
            },
            {
                'title': 'Книга',
                'author_id': author['id'],
                'year': 'текст'
            },
            {
                'title': 'Книга',
                'author_id': author['id'],
                'year': True
            }
        ]

        for data in cases:
            with self.subTest(data=data):
                response = self.client.post(
                    '/api/books/',
                    json=data
                )

                self.assertEqual(response.status_code, 400)

        response = self.client.get('/api/books/')

        self.assertEqual(response.get_json(), [])

    def test_invalid_author_data(self):
        """Проверка некорректных параметров автора."""

        cases = [
            {},
            {'name': ''},
            {'name': '    '},
            {'name': 123},
            {'name': 'Автор', 'birth_year': -1},
            {'name': 'Автор', 'death_year': 0},
            {
                'name': 'Автор',
                'birth_year': 1900,
                'death_year': 1800
            }
        ]

        for data in cases:
            with self.subTest(data=data):
                response = self.client.post(
                    '/api/authors/',
                    json=data
                )

                self.assertEqual(response.status_code, 400)

        response = self.client.get('/api/authors/')

        self.assertEqual(response.get_json(), [])

    def test_book_with_deleted_author(self):
        """Запрет создания книги удалённого автора."""

        author = self.create_author()

        response = self.client.delete(
            f"/api/authors/{author['id']}?confirm=true"
        )

        self.assertEqual(response.status_code, 200)

        response = self.client.post(
            '/api/books/',
            json={
                'title': 'Тестовая книга',
                'author_id': author['id']
            }
        )

        self.assertEqual(response.status_code, 400)

    def test_zero_circulation(self):
        """Допустимость нулевого тиража."""

        author = self.create_author()

        book = self.create_book(
            author['id'],
            circulation=0
        )

        self.assertEqual(book['circulation'], 0)


class TestWebInterface(BaseTestCase):
    """Проверка пользовательского веб-интерфейса."""

    def test_pages_available(self):
        """Доступность основных HTML-страниц."""

        author = self.create_author()
        book = self.create_book(author['id'])

        urls = [
            '/',
            '/authors',
            '/books/add',
            '/authors/add',
            f"/books/{book['id']}/edit",
            f"/authors/{author['id']}/edit",
            '/archive',
            '/stats',
            '/swagger'
        ]

        for url in urls:
            with self.subTest(url=url):
                response = self.client.get(url)

                self.assertEqual(response.status_code, 200)
                self.assertIn('text/html', response.content_type)

    def test_web_create_author(self):
        """Добавление автора посредством HTML-формы."""

        response = self.client.post(
            '/authors/add',
            data={
                'name': 'Гоголь Н. В.',
                'country': 'Россия',
                'birth_year': '1809',
                'death_year': '1852'
            },
            follow_redirects=True
        )

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            'Гоголь Н. В.',
            response.get_data(as_text=True)
        )

        response = self.client.get('/api/authors/')

        self.assertEqual(len(response.get_json()), 1)

    def test_web_create_book(self):
        """Добавление книги посредством HTML-формы."""

        author = self.create_author()

        response = self.client.post(
            '/books/add',
            data={
                'title': 'Капитанская дочка',
                'genre': 'Роман',
                'year': '1836',
                'page_count': '240',
                'circulation': '8000',
                'author_id': str(author['id'])
            },
            follow_redirects=True
        )

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            'Капитанская дочка',
            response.get_data(as_text=True)
        )

        response = self.client.get('/api/books/')

        self.assertEqual(len(response.get_json()), 1)

    def test_web_invalid_book(self):
        """Обработка ошибки заполнения формы книги."""

        author = self.create_author()

        response = self.client.post(
            '/books/add',
            data={
                'title': 'Тестовая книга',
                'page_count': '-10',
                'author_id': str(author['id'])
            }
        )

        self.assertEqual(response.status_code, 400)

        self.assertIn(
            'Количество страниц',
            response.get_data(as_text=True)
        )

        response = self.client.get('/api/books/')

        self.assertEqual(response.get_json(), [])


class TestVerification(BaseTestCase):
    """Проверка механизма верификации приложения."""

    def test_verification_header(self):
        """Проверка формирования X-Verify-Hash."""

        author = self.create_author()

        book = self.create_book(
            author['id'],
            title=VERIFY_TOKEN
        )

        response = self.client.get('/api/books/')

        self.assertEqual(response.status_code, 200)

        body = response.get_data(as_text=True)

        self.assertIn(VERIFY_TOKEN, body)
        self.assertIn('X-Verify-Hash', response.headers)

        records = response.get_json()

        self.assertTrue(
            any(
                record['id'] == book['id']
                and record['title'] == VERIFY_TOKEN
                for record in records
            )
        )

        received_hash = response.headers['X-Verify-Hash']

        self.assertRegex(received_hash, r'^[0-9a-f]{64}$')

        normalized = '\n'.join(
            re.sub(r'\s+', ' ', line.strip())
            for line in body.split('\n')
            if line.strip()
        )

        expected_hash = hashlib.sha256(
            normalized.encode('utf-8')
        ).hexdigest()

        self.assertEqual(received_hash, expected_hash)

    def test_no_token_no_header(self):
        """Отсутствие заголовка при отсутствии токена."""

        author = self.create_author()

        self.create_book(author['id'])

        response = self.client.get('/api/books/')

        self.assertEqual(response.status_code, 200)

        self.assertNotIn(
            'X-Verify-Hash',
            response.headers
        )

    def test_post_without_hash(self):
        """Заголовок не должен добавляться к POST-ответу."""

        author = self.create_author()

        response = self.client.post(
            '/api/books/',
            json={
                'title': VERIFY_TOKEN,
                'author_id': author['id']
            }
        )

        self.assertEqual(response.status_code, 201)

        self.assertNotIn(
            'X-Verify-Hash',
            response.headers
        )

    def test_deleted_token(self):
        """Удалённая проверочная запись скрыта из основной выборки."""

        author = self.create_author()

        book = self.create_book(
            author['id'],
            title=VERIFY_TOKEN
        )

        response = self.client.delete(
            f"/api/books/{book['id']}?confirm=true"
        )

        self.assertEqual(response.status_code, 200)

        response = self.client.get('/api/books/')

        self.assertEqual(response.status_code, 200)

        self.assertNotIn(
            VERIFY_TOKEN,
            response.get_data(as_text=True)
        )

        self.assertNotIn(
            'X-Verify-Hash',
            response.headers
        )


if __name__ == '__main__':
    unittest.main()
