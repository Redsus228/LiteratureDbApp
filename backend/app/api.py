from flask import request
from flask_restx import Api, Resource, Namespace, fields
from sqlalchemy import func
from .models import db, Author, Book

api = Api(title='Library API', version='1.0', doc='/swagger', prefix='/api')

book_model = api.model('Book', {
    'id': fields.Integer(readonly=True),
    'title': fields.String(required=True),
    'year': fields.Integer,
    'genre': fields.String,
    'publisher': fields.String,
    'isbn': fields.String,
    'author_id': fields.Integer(required=True),
    'author_name': fields.String(attribute='author.name', readonly=True),
    'is_deleted': fields.Boolean(readonly=True),
})

book_create_model = api.model('BookCreate', {
    'title': fields.String(required=True),
    'year': fields.Integer,
    'genre': fields.String,
    'publisher': fields.String,
    'isbn': fields.String,
    'author_id': fields.Integer(required=True),
})

author_model = api.model('Author', {
    'id': fields.Integer(readonly=True),
    'name': fields.String(required=True),
    'country': fields.String,
    'biography': fields.String,
    'birth_year': fields.Integer,
    'is_deleted': fields.Boolean(readonly=True),
})

author_create_model = api.model('AuthorCreate', {
    'name': fields.String(required=True),
    'country': fields.String,
    'biography': fields.String,
    'birth_year': fields.Integer,
})

books_ns = Namespace('books', description='Книги')
api.add_namespace(books_ns)

books_parser = books_ns.parser()
books_parser.add_argument('q', type=str, location='args')
books_parser.add_argument('author_id', type=int, location='args')
books_parser.add_argument(
    'sort',
    choices=(
        'id', '-id',
        'title', '-title',
        'year', '-year',
        'author_id', '-author_id',
        'genre', '-genre',
        'publisher', '-publisher',
        'isbn', '-isbn',
        'is_deleted', '-is_deleted',
        'author', '-author',
    ),
    location='args',
)
books_parser.add_argument('include_deleted', type=bool, location='args', default=False)


def _apply_book_sort(query, sort):
    if not sort:
        return query

    field = sort.lstrip('-')
    if field == 'author':
        query = query.join(Author, Book.author_id == Author.id)
        column = Author.name
    elif hasattr(Book, field):
        column = getattr(Book, field)
    else:
        return query

    return query.order_by(column.desc() if sort.startswith('-') else column)


def _num(value):
    return None if value is None else float(value)


@books_ns.route('/')
class BookList(Resource):
    @books_ns.marshal_list_with(book_model)
    @books_ns.expect(books_parser)
    def get(self):
        args = books_parser.parse_args()
        query = Book.query

        if not args.get('include_deleted'):
            query = query.filter(Book.is_deleted == False)

        if args['q']:
            query = query.filter(Book.title.ilike(f"%{args['q']}%"))

        if args['author_id']:
            query = query.filter(Book.author_id == args['author_id'])

        query = _apply_book_sort(query, args['sort'])
        return query.all()

    @books_ns.expect(book_create_model)
    @books_ns.marshal_with(book_model, code=201)
    def post(self):
        payload = books_ns.payload or {}
        data = {
            k: payload.get(k)
            for k in ('title', 'year', 'genre', 'publisher', 'isbn', 'author_id')
            if k in payload
        }

        if not data.get('title'):
            books_ns.abort(400, 'Поле title обязательно')
        if not data.get('author_id'):
            books_ns.abort(400, 'Поле author_id обязательно')

        author = Author.query.filter_by(
            id=data['author_id'],
            is_deleted=False
        ).first()
        if not author:
            books_ns.abort(400, 'Автор не найден или удалён')

        book = Book(**data)
        db.session.add(book)
        db.session.commit()
        return book, 201


@books_ns.route('/stats')
class BookStats(Resource):
    def get(self):
        row = db.session.query(
            func.count(Book.id),
            func.min(Book.id), func.max(Book.id), func.avg(Book.id),
            func.min(Book.year), func.max(Book.year), func.avg(Book.year),
            func.min(Book.author_id), func.max(Book.author_id), func.avg(Book.author_id),
        ).filter(Book.is_deleted == False).one()

        return {
            'count': row[0],
            'id': {'min': row[1], 'max': row[2], 'avg': _num(row[3])},
            'year': {'min': row[4], 'max': row[5], 'avg': _num(row[6])},
            'author_id': {'min': row[7], 'max': row[8], 'avg': _num(row[9])},
        }


@books_ns.route('/<int:id>')
class BookDetail(Resource):
    @books_ns.marshal_with(book_model)
    def get(self, id):
        return Book.query.filter_by(
            id=id,
            is_deleted=False
        ).first_or_404(description="Книга не найдена")

    @books_ns.expect(book_create_model)
    @books_ns.marshal_with(book_model)
    def put(self, id):
        book = Book.query.filter_by(
            id=id,
            is_deleted=False
        ).first_or_404(description="Книга не найдена")

        payload = books_ns.payload or {}
        data = {
            k: payload.get(k)
            for k in ('title', 'year', 'genre', 'publisher', 'isbn', 'author_id')
            if k in payload
        }

        if 'author_id' in data:
            author = Author.query.filter_by(
                id=data['author_id'],
                is_deleted=False
            ).first()
            if not author:
                books_ns.abort(400, 'Автор не найден или удалён')

        for key, value in data.items():
            setattr(book, key, value)

        db.session.commit()
        return book

    @books_ns.response(200, 'Книга удалена')
    @books_ns.response(400, 'Требуется подтверждение')
    def delete(self, id):
        confirm = request.args.get('confirm', '').lower() in ('true', '1', 'yes')
        if not confirm:
            return {'message': 'Для удаления необходимо подтверждение: ?confirm=true'}, 400

        book = Book.query.filter_by(
            id=id,
            is_deleted=False
        ).first_or_404(description="Книга не найдена")

        book.is_deleted = True
        db.session.commit()
        return {'message': 'Книга перемещена в архив (soft delete)', 'id': id}, 200


@books_ns.route('/<int:id>/restore')
class BookRestore(Resource):
    @books_ns.response(200, 'Книга восстановлена')
    @books_ns.marshal_with(book_model)
    def post(self, id):
        book = Book.query.filter_by(
            id=id,
            is_deleted=True
        ).first_or_404(description="Книга не найдена в архиве")

        book.is_deleted = False
        db.session.commit()
        return book


authors_ns = Namespace('authors', description='Авторы')
api.add_namespace(authors_ns)

authors_parser = authors_ns.parser()
authors_parser.add_argument('include_deleted', type=bool, location='args', default=False)
authors_parser.add_argument(
    'sort',
    choices=(
        'id', '-id',
        'name', '-name',
        'country', '-country',
        'birth_year', '-birth_year',
        'is_deleted', '-is_deleted',
    ),
    location='args',
)


def _apply_author_sort(query, sort):
    if not sort:
        return query
    field = sort.lstrip('-')
    if not hasattr(Author, field):
        return query
    column = getattr(Author, field)
    return query.order_by(column.desc() if sort.startswith('-') else column)


@authors_ns.route('/')
class AuthorList(Resource):
    @authors_ns.marshal_list_with(author_model)
    @authors_ns.expect(authors_parser)
    def get(self):
        args = authors_parser.parse_args()
        query = Author.query

        if not args.get('include_deleted'):
            query = query.filter(Author.is_deleted == False)

        query = _apply_author_sort(query, args['sort'])
        return query.order_by(Author.name).all() if not args['sort'] else query.all()

    @authors_ns.expect(author_create_model)
    @authors_ns.marshal_with(author_model, code=201)
    def post(self):
        payload = authors_ns.payload or {}
        data = {
            k: payload.get(k)
            for k in ('name', 'country', 'biography', 'birth_year')
            if k in payload
        }

        if not data.get('name'):
            authors_ns.abort(400, 'Поле name обязательно')

        author = Author(**data)
        db.session.add(author)
        db.session.commit()
        return author, 201


@authors_ns.route('/stats')
class AuthorStats(Resource):
    def get(self):
        row = db.session.query(
            func.count(Author.id),
            func.min(Author.id), func.max(Author.id), func.avg(Author.id),
            func.min(Author.birth_year), func.max(Author.birth_year), func.avg(Author.birth_year),
        ).filter(Author.is_deleted == False).one()

        return {
            'count': row[0],
            'id': {'min': row[1], 'max': row[2], 'avg': _num(row[3])},
            'birth_year': {'min': row[4], 'max': row[5], 'avg': _num(row[6])},
        }


@authors_ns.route('/<int:id>')
class AuthorDetail(Resource):
    @authors_ns.marshal_with(author_model)
    def get(self, id):
        return Author.query.filter_by(
            id=id,
            is_deleted=False
        ).first_or_404(description="Автор не найден")

    @authors_ns.expect(author_create_model)
    @authors_ns.marshal_with(author_model)
    def put(self, id):
        author = Author.query.filter_by(
            id=id,
            is_deleted=False
        ).first_or_404(description="Автор не найден")

        payload = authors_ns.payload or {}
        for key in ('name', 'country', 'biography', 'birth_year'):
            if key in payload:
                setattr(author, key, payload[key])

        db.session.commit()
        return author

    @authors_ns.response(200, 'Автор удалён')
    def delete(self, id):
        confirm = request.args.get('confirm', '').lower() in ('true', '1', 'yes')
        if not confirm:
            return {'message': 'Для удаления необходимо подтверждение: ?confirm=true'}, 400

        author = Author.query.filter_by(
            id=id,
            is_deleted=False
        ).first_or_404(description="Автор не найден")

        author.is_deleted = True
        for book in author.books:
            book.is_deleted = True

        db.session.commit()
        return {'message': 'Автор и его книги перемещены в архив', 'id': id}, 200


@authors_ns.route('/<int:id>/restore')
class AuthorRestore(Resource):
    @authors_ns.response(200, 'Автор восстановлен')
    @authors_ns.marshal_with(author_model)
    def post(self, id):
        author = Author.query.filter_by(
            id=id,
            is_deleted=True
        ).first_or_404(description="Автор не найден в архиве")

        author.is_deleted = False
        db.session.commit()
        return author