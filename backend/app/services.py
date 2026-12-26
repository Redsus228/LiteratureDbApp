from sqlalchemy import func
from sqlalchemy.exc import SQLAlchemyError

from .models import db, Author, Book

BOOK_SORT_FIELDS = {
    'id': Book.id,
    'title': Book.title,
    'genre': Book.genre,
    'year': Book.year,
    'page_count': Book.page_count,
    'circulation': Book.circulation,
    'author_id': Book.author_id,
    'is_deleted': Book.is_deleted,
    'author': Author.name
}

AUTHOR_SORT_FIELDS = {
    'id': Author.id,
    'name': Author.name,
    'country': Author.country,
    'birth_year': Author.birth_year,
    'death_year': Author.death_year,
    'is_deleted': Author.is_deleted
}

BOOK_NUMERIC_FIELDS = {
    'id': Book.id,
    'year': Book.year,
    'page_count': Book.page_count,
    'circulation': Book.circulation,
    'author_id': Book.author_id
}

AUTHOR_NUMERIC_FIELDS = {
    'id': Author.id,
    'birth_year': Author.birth_year,
    'death_year': Author.death_year
}


def validate_text(value, field_name, max_length, required=False):
    """Проверка строкового значения."""

    if value is None:
        value = ''

    if not isinstance(value, str):
        raise ValueError(f'Поле «{field_name}» должно быть строкой')

    value = value.strip()

    if required and not value:
        raise ValueError(f'Поле «{field_name}» обязательно')

    if len(value) > max_length:
        raise ValueError(
            f'Поле «{field_name}» не должно превышать '
            f'{max_length} символов'
        )

    return value or None


def validate_integer(value, field_name, minimum=1, required=False):
    """Проверка целочисленного значения."""

    if value is None or value == '':
        if required:
            raise ValueError(f'Поле «{field_name}» обязательно')
        return None

    if isinstance(value, bool):
        raise ValueError(
            f'Поле «{field_name}» должно быть целым числом'
        )

    if isinstance(value, str):
        try:
            value = int(value.strip())
        except ValueError:
            raise ValueError(
                f'Поле «{field_name}» должно быть целым числом'
            ) from None

    if not isinstance(value, int):
        raise ValueError(
            f'Поле «{field_name}» должно быть целым числом'
        )

    if value < minimum:
        raise ValueError(
            f'Значение поля «{field_name}» должно быть '
            f'не меньше {minimum}'
        )

    if value > 9223372036854775807:
        raise ValueError(
            f'Значение поля «{field_name}» слишком велико'
        )

    return value


def validate_author(data):
    """Проверка и подготовка данных автора."""

    name = validate_text(
        data.get('name'), 'Имя автора', 120, required=True
    )

    country = validate_text(
        data.get('country'), 'Страна', 120
    )

    birth_year = validate_integer(
        data.get('birth_year'), 'Год рождения'
    )

    death_year = validate_integer(
        data.get('death_year'), 'Год смерти'
    )

    if birth_year is not None and death_year is not None:
        if death_year < birth_year:
            raise ValueError(
                'Год смерти не может быть меньше года рождения'
            )

    return {
        'name': name,
        'country': country,
        'birth_year': birth_year,
        'death_year': death_year
    }


def validate_book(data):
    """Проверка и подготовка данных книги."""

    title = validate_text(
        data.get('title'), 'Название', 200, required=True
    )

    genre = validate_text(
        data.get('genre'), 'Жанр', 100
    )

    year = validate_integer(
        data.get('year'), 'Год издания'
    )

    page_count = validate_integer(
        data.get('page_count'), 'Количество страниц'
    )

    circulation = validate_integer(
        data.get('circulation'), 'Тираж', minimum=0
    )

    author_id = validate_integer(
        data.get('author_id'), 'Автор', required=True
    )

    author = db.session.get(Author, author_id)

    if author is None or author.is_deleted:
        raise ValueError('Выбранный автор не найден или удалён')

    return {
        'title': title,
        'genre': genre,
        'year': year,
        'page_count': page_count,
        'circulation': circulation,
        'author_id': author_id
    }


def save_changes():
    """Сохранение изменений в базе данных."""

    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        raise


def save_author(data, author=None):
    """Создание или изменение записи об авторе."""

    values = validate_author(data)

    if author is None:
        author = Author()
        db.session.add(author)
    elif author.is_deleted:
        raise ValueError('Нельзя изменить удалённого автора')

    for field, value in values.items():
        setattr(author, field, value)

    save_changes()

    return author


def save_book(data, book=None):
    """Создание или изменение записи о книге."""

    values = validate_book(data)

    if book is None:
        book = Book()
        db.session.add(book)
    elif book.is_deleted:
        raise ValueError('Нельзя изменить удалённую книгу')

    for field, value in values.items():
        setattr(book, field, value)

    save_changes()

    return book


def apply_sort(query, sort, allowed_fields):
    """Сортировка записей по выбранному полю."""

    descending = sort.startswith('-')
    field_name = sort[1:] if descending else sort

    if field_name not in allowed_fields:
        raise ValueError('Недопустимое поле сортировки')

    column = allowed_fields[field_name]

    if field_name == 'author':
        query = query.join(Author, Book.author_id == Author.id)

    if isinstance(column.type, db.String):
        column = func.casefold(column)

    order = column.desc() if descending else column.asc()

    query = query.order_by(order)

    if field_name != 'id':
        query = query.order_by(allowed_fields['id'].asc())

    return query


def get_books(
        q='',
        author_id=None,
        sort='title',
        include_deleted=False
):
    """Получение книг с поиском, фильтрацией и сортировкой."""

    query = Book.query

    if not include_deleted:
        query = query.filter_by(is_deleted=False)

    if q and q.strip():
        search = q.strip().casefold()

        query = query.filter(
            func.instr(func.casefold(Book.title), search) > 0
        )

    if author_id is not None:
        query = query.filter(Book.author_id == author_id)

    query = apply_sort(query, sort, BOOK_SORT_FIELDS)

    return query.all()


def get_authors(sort='name', include_deleted=False):
    """Получение списка авторов с сортировкой."""

    query = Author.query

    if not include_deleted:
        query = query.filter_by(is_deleted=False)

    query = apply_sort(query, sort, AUTHOR_SORT_FIELDS)

    return query.all()


def delete_book(book):
    """Перемещение книги в архив."""

    if book.is_deleted:
        raise ValueError('Книга уже находится в архиве')

    book.is_deleted = True

    save_changes()


def delete_author(author):
    """Перемещение автора и его книг в архив."""

    if author.is_deleted:
        raise ValueError('Автор уже находится в архиве')

    author.is_deleted = True

    for book in author.books:
        book.is_deleted = True

    save_changes()


def restore_book(book):
    """Восстановление книги из архива."""

    if not book.is_deleted:
        raise ValueError('Книга не находится в архиве')

    if book.author is None or book.author.is_deleted:
        raise ValueError(
            'Сначала необходимо восстановить автора книги'
        )

    book.is_deleted = False

    save_changes()


def restore_author(author):
    """Восстановление автора из архива."""

    if not author.is_deleted:
        raise ValueError('Автор не находится в архиве')

    author.is_deleted = False

    save_changes()


def calculate_stats(model, numeric_fields):
    """Расчёт статистики по числовым полям модели."""

    expressions = [
        func.count(model.id).label('count')
    ]

    for name, column in numeric_fields.items():
        expressions.extend([
            func.min(column).label(f'{name}_min'),
            func.max(column).label(f'{name}_max'),
            func.avg(column).label(f'{name}_avg')
        ])

    row = (
        db.session.query(*expressions)
        .filter(model.is_deleted.is_(False))
        .one()
    )

    values = row._mapping

    result = {
        'count': values['count']
    }

    for name in numeric_fields:
        average = values[f'{name}_avg']

        result[name] = {
            'min': values[f'{name}_min'],
            'max': values[f'{name}_max'],
            'avg': float(average) if average is not None else None
        }

    return result


def get_book_stats():
    """Статистические показатели книг."""

    return calculate_stats(Book, BOOK_NUMERIC_FIELDS)


def get_author_stats():
    """Статистические показатели авторов."""

    return calculate_stats(Author, AUTHOR_NUMERIC_FIELDS)
