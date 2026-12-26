from flask import current_app, request
from flask_restx import Api, Namespace, Resource, fields, inputs
from sqlalchemy.exc import SQLAlchemyError

from .models import db, Author, Book
from . import services

api = Api(
    title='API литературного каталога',
    version='1.0',
    description=(
        'Программный интерфейс для управления литературными '
        'произведениями и их авторами'
    ),
    doc='/swagger',
    prefix='/api'
)

books_ns = Namespace(
    'books',
    description='Управление литературными произведениями'
)

authors_ns = Namespace(
    'authors',
    description='Управление авторами'
)

api.add_namespace(books_ns)
api.add_namespace(authors_ns)

# Входные данные книги
book_input = api.model('BookInput', {
    'title': fields.String(
        required=True,
        min_length=1,
        max_length=200,
        description='Название произведения',
        example='Евгений Онегин'
    ),
    'genre': fields.String(
        max_length=100,
        description='Жанр произведения',
        example='Роман в стихах'
    ),
    'year': fields.Integer(
        min=1,
        description='Год издания',
        example=1833
    ),
    'page_count': fields.Integer(
        min=1,
        description='Количество страниц',
        example=320
    ),
    'circulation': fields.Integer(
        min=0,
        description='Тираж',
        example=10000
    ),
    'author_id': fields.Integer(
        required=True,
        min=1,
        description='Идентификатор автора',
        example=1
    )
})

# Выходные данные книги
book_model = api.inherit('Book', book_input, {
    'id': fields.Integer(
        readonly=True,
        description='Идентификатор книги'
    ),
    'author_name': fields.String(
        attribute='author.name',
        readonly=True,
        description='Имя автора'
    ),
    'is_deleted': fields.Boolean(
        readonly=True,
        description='Признак мягкого удаления'
    )
})

# Входные данные автора
author_input = api.model('AuthorInput', {
    'name': fields.String(
        required=True,
        min_length=1,
        max_length=120,
        description='ФИО автора',
        example='Пушкин А. С.'
    ),
    'country': fields.String(
        max_length=120,
        description='Страна',
        example='Россия'
    ),
    'birth_year': fields.Integer(
        min=1,
        description='Год рождения',
        example=1799
    ),
    'death_year': fields.Integer(
        min=1,
        description='Год смерти',
        example=1837
    )
})

# Выходные данные автора
author_model = api.inherit('Author', author_input, {
    'id': fields.Integer(
        readonly=True,
        description='Идентификатор автора'
    ),
    'is_deleted': fields.Boolean(
        readonly=True,
        description='Признак мягкого удаления'
    )
})

# Статистические показатели числового поля
numeric_stats_model = api.model('NumericStats', {
    'min': fields.Integer(
        description='Минимальное значение'
    ),
    'max': fields.Integer(
        description='Максимальное значение'
    ),
    'avg': fields.Float(
        description='Среднее арифметическое значение'
    )
})

# Статистика литературных произведений
book_stats_model = api.model('BookStats', {
    'count': fields.Integer(
        description='Количество активных книг'
    ),
    **{
        name: fields.Nested(numeric_stats_model)
        for name in services.BOOK_NUMERIC_FIELDS
    }
})

# Статистика авторов
author_stats_model = api.model('AuthorStats', {
    'count': fields.Integer(
        description='Количество активных авторов'
    ),
    **{
        name: fields.Nested(numeric_stats_model)
        for name in services.AUTHOR_NUMERIC_FIELDS
    }
})


def sort_choices(sort_fields):
    """Формирование вариантов направления сортировки."""

    choices = []

    for name in sort_fields:
        choices.append(name)
        choices.append(f'-{name}')

    return choices


books_parser = books_ns.parser()

books_parser.add_argument(
    'q',
    type=str,
    location='args',
    default='',
    help='Поиск по названию произведения'
)

books_parser.add_argument(
    'author_id',
    type=inputs.positive,
    location='args',
    help='Фильтрация по идентификатору автора'
)

books_parser.add_argument(
    'sort',
    type=str,
    location='args',
    choices=sort_choices(services.BOOK_SORT_FIELDS),
    default='title',
    help='Поле и направление сортировки'
)

books_parser.add_argument(
    'include_deleted',
    type=inputs.boolean,
    location='args',
    default=False,
    help='Включить архивные записи'
)

authors_parser = authors_ns.parser()

authors_parser.add_argument(
    'sort',
    type=str,
    location='args',
    choices=sort_choices(services.AUTHOR_SORT_FIELDS),
    default='name',
    help='Поле и направление сортировки'
)

authors_parser.add_argument(
    'include_deleted',
    type=inputs.boolean,
    location='args',
    default=False,
    help='Включить архивные записи'
)
delete_parser = api.parser()

delete_parser.add_argument(
    'confirm',
    type=inputs.boolean,
    location='args',
    default=False,
    help='Подтверждение удаления записи'
)


def get_payload(namespace):
    """Получение JSON-объекта из тела запроса."""

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        namespace.abort(400, 'Ожидается JSON-объект')

    return data


def get_record(namespace, model, record_id, deleted=False):
    """Получение активной или архивной записи."""

    record = db.session.get(model, record_id)

    if record is None or record.is_deleted != deleted:
        namespace.abort(404, 'Запись не найдена')

    return record


def execute_operation(namespace, operation, *args, **kwargs):
    """Выполнение операции с обработкой ошибок."""

    try:
        return operation(*args, **kwargs)

    except ValueError as error:
        namespace.abort(400, str(error))

    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception('Ошибка работы с базой данных')
        namespace.abort(500, 'Ошибка работы с базой данных')


def check_confirmation(namespace):
    """Проверка подтверждения удаления."""

    args = delete_parser.parse_args()

    if not args['confirm']:
        namespace.abort(
            400,
            'Для удаления необходимо подтверждение: ?confirm=true'
        )


@books_ns.route('/')
class BookList(Resource):

    @books_ns.doc(description='Получение списка литературных произведений')
    @books_ns.expect(books_parser)
    @books_ns.marshal_list_with(book_model)
    def get(self):
        """Получить список книг."""

        args = books_parser.parse_args()

        return execute_operation(
            books_ns,
            services.get_books,
            q=args['q'],
            author_id=args['author_id'],
            sort=args['sort'],
            include_deleted=args['include_deleted']
        )

    @books_ns.doc(description='Добавление нового произведения')
    @books_ns.expect(book_input, validate=True)
    @books_ns.marshal_with(book_model, code=201)
    @books_ns.response(400, 'Некорректные данные книги')
    def post(self):
        """Добавить книгу."""

        data = get_payload(books_ns)

        book = execute_operation(
            books_ns,
            services.save_book,
            data
        )

        return book, 201


@books_ns.route('/<int:id>')
@books_ns.param('id', 'Идентификатор книги')
@books_ns.response(404, 'Книга не найдена')
class BookDetail(Resource):

    @books_ns.marshal_with(book_model)
    def get(self, id):
        """Получить книгу по идентификатору."""

        return get_record(books_ns, Book, id)

    @books_ns.expect(book_input, validate=True)
    @books_ns.marshal_with(book_model)
    @books_ns.response(400, 'Некорректные данные книги')
    def put(self, id):
        """Полностью обновить сведения о книге."""

        book = get_record(books_ns, Book, id)
        data = get_payload(books_ns)

        return execute_operation(
            books_ns,
            services.save_book,
            data,
            book
        )

    @books_ns.expect(delete_parser)
    @books_ns.response(200, 'Книга перемещена в архив')
    @books_ns.response(400, 'Требуется подтверждение удаления')
    def delete(self, id):
        """Переместить книгу в архив."""

        check_confirmation(books_ns)

        book = get_record(books_ns, Book, id)

        execute_operation(
            books_ns,
            services.delete_book,
            book
        )

        return {
            'message': 'Книга перемещена в архив',
            'id': id
        }, 200


@books_ns.route('/<int:id>/restore')
@books_ns.param('id', 'Идентификатор книги')
class BookRestore(Resource):

    @books_ns.marshal_with(book_model)
    @books_ns.response(400, 'Автор книги находится в архиве')
    @books_ns.response(404, 'Книга не найдена в архиве')
    def post(self, id):
        """Восстановить книгу из архива."""

        book = get_record(
            books_ns,
            Book,
            id,
            deleted=True
        )

        execute_operation(
            books_ns,
            services.restore_book,
            book
        )

        return book, 200


@books_ns.route('/stats')
class BookStats(Resource):

    @books_ns.marshal_with(book_stats_model)
    def get(self):
        """Получить статистику по числовым полям книг."""

        return execute_operation(
            books_ns,
            services.get_book_stats
        )


@authors_ns.route('/')
class AuthorList(Resource):

    @authors_ns.expect(authors_parser)
    @authors_ns.marshal_list_with(author_model)
    def get(self):
        """Получить список авторов."""

        args = authors_parser.parse_args()

        return execute_operation(
            authors_ns,
            services.get_authors,
            sort=args['sort'],
            include_deleted=args['include_deleted']
        )

    @authors_ns.expect(author_input, validate=True)
    @authors_ns.marshal_with(author_model, code=201)
    @authors_ns.response(400, 'Некорректные данные автора')
    def post(self):
        """Добавить автора."""

        data = get_payload(authors_ns)

        author = execute_operation(
            authors_ns,
            services.save_author,
            data
        )

        return author, 201


@authors_ns.route('/<int:id>')
@authors_ns.param('id', 'Идентификатор автора')
@authors_ns.response(404, 'Автор не найден')
class AuthorDetail(Resource):

    @authors_ns.marshal_with(author_model)
    def get(self, id):
        """Получить автора по идентификатору."""

        return get_record(authors_ns, Author, id)

    @authors_ns.expect(author_input, validate=True)
    @authors_ns.marshal_with(author_model)
    @authors_ns.response(400, 'Некорректные данные автора')
    def put(self, id):
        """Полностью обновить сведения об авторе."""

        author = get_record(authors_ns, Author, id)
        data = get_payload(authors_ns)

        return execute_operation(
            authors_ns,
            services.save_author,
            data,
            author
        )

    @authors_ns.expect(delete_parser)
    @authors_ns.response(200, 'Автор и его книги перемещены в архив')
    @authors_ns.response(400, 'Требуется подтверждение удаления')
    def delete(self, id):
        """Переместить автора и его книги в архив."""

        check_confirmation(authors_ns)

        author = get_record(authors_ns, Author, id)

        execute_operation(
            authors_ns,
            services.delete_author,
            author
        )

        return {
            'message': 'Автор и его книги перемещены в архив',
            'id': id
        }, 200


@authors_ns.route('/<int:id>/restore')
@authors_ns.param('id', 'Идентификатор автора')
class AuthorRestore(Resource):

    @authors_ns.marshal_with(author_model)
    @authors_ns.response(404, 'Автор не найден в архиве')
    def post(self, id):
        """Восстановить автора из архива."""

        author = get_record(
            authors_ns,
            Author,
            id,
            deleted=True
        )

        execute_operation(
            authors_ns,
            services.restore_author,
            author
        )

        return author, 200


@authors_ns.route('/stats')
class AuthorStats(Resource):

    @authors_ns.marshal_with(author_stats_model)
    def get(self):
        """Получить статистику по числовым полям авторов."""

        return execute_operation(
            authors_ns,
            services.get_author_stats
        )
