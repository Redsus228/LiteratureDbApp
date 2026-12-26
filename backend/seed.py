from app import create_app, db
from app.models import Author, Book

AUTHORS = [
    {
        'name': 'Пушкин А. С.',
        'country': 'Россия',
        'birth_year': 1799,
        'death_year': 1837
    },
    {
        'name': 'Лермонтов М. Ю.',
        'country': 'Россия',
        'birth_year': 1814,
        'death_year': 1841
    },
    {
        'name': 'Гоголь Н. В.',
        'country': 'Россия',
        'birth_year': 1809,
        'death_year': 1852
    },
    {
        'name': 'Толстой Л. Н.',
        'country': 'Россия',
        'birth_year': 1828,
        'death_year': 1910
    }
]

BOOKS = [
    {
        'title': 'Евгений Онегин',
        'genre': 'Роман в стихах',
        'year': 1833,
        'page_count': 320,
        'circulation': 10000,
        'author': 'Пушкин А. С.'
    },
    {
        'title': 'Капитанская дочка',
        'genre': 'Роман',
        'year': 1836,
        'page_count': 240,
        'circulation': 8000,
        'author': 'Пушкин А. С.'
    },
    {
        'title': 'Пиковая дама',
        'genre': 'Повесть',
        'year': 1834,
        'page_count': 160,
        'circulation': 5000,
        'author': 'Пушкин А. С.'
    },
    {
        'title': 'Герой нашего времени',
        'genre': 'Роман',
        'year': 1840,
        'page_count': 320,
        'circulation': 12000,
        'author': 'Лермонтов М. Ю.'
    },
    {
        'title': 'Мёртвые души',
        'genre': 'Поэма',
        'year': 1842,
        'page_count': 480,
        'circulation': 15000,
        'author': 'Гоголь Н. В.'
    },
    {
        'title': 'Война и мир',
        'genre': 'Роман',
        'year': 1869,
        'page_count': 1280,
        'circulation': 20000,
        'author': 'Толстой Л. Н.'
    },
    {
        'title': 'Анна Каренина',
        'genre': 'Роман',
        'year': 1878,
        'page_count': 800,
        'circulation': 10000,
        'author': 'Толстой Л. Н.'
    }
]


def seed_database():
    """Заполнение пустой базы демонстрационными данными."""

    if Author.query.first() or Book.query.first():
        print('База данных уже содержит записи.')
        print('Повторное заполнение отменено.')
        return

    try:
        authors = {}

        for data in AUTHORS:
            author = Author(**data)

            db.session.add(author)
            authors[author.name] = author

        db.session.flush()

        for data in BOOKS:
            book_data = data.copy()

            author_name = book_data.pop('author')

            book = Book(
                **book_data,
                author_id=authors[author_name].id
            )

            db.session.add(book)

        db.session.commit()

        print('База данных успешно заполнена.')
        print(f'Добавлено авторов: {len(AUTHORS)}')
        print(f'Добавлено книг: {len(BOOKS)}')

    except Exception:
        db.session.rollback()
        raise


if __name__ == '__main__':
    app = create_app()

    with app.app_context():
        seed_database()
