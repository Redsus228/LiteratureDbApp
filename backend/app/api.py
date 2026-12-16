from flask import request
from flask_restx import Api, Resource, Namespace, fields
from .models import db, Author, Book

api = Api(title='Library API', version='1.0', doc='/swagger', prefix='/api')

book_model = api.model('Book', {
    'id': fields.Integer(readonly=True),
    'title': fields.String(required=True),
    'year': fields.Integer,
    'author_id': fields.Integer(required=True),
    'author_name': fields.String(attribute='author.name', readonly=True),
    'is_deleted': fields.Boolean(readonly=True),
})

book_create_model = api.model('BookCreate', {
    'title': fields.String(required=True),
    'year': fields.Integer,
    'author_id': fields.Integer(required=True),
})

author_model = api.model('Author', {
    'id': fields.Integer(readonly=True),
    'name': fields.String(required=True),
    'is_deleted': fields.Boolean(readonly=True),
})

books_ns = Namespace('books', description='Книги')
api.add_namespace(books_ns)

books_parser = books_ns.parser()
books_parser.add_argument('q', type=str, location='args')
books_parser.add_argument('author_id', type=int, location='args')
books_parser.add_argument(
    'sort',
    choices=('title', '-title', 'year', '-year', 'author', '-author'),
    location='args',
)
books_parser.add_argument('include_deleted', type=bool, location='args', default=False)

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
        if args['sort']:
            field = args['sort'].lstrip('-')
            if field == 'author':
                query = query.join(Author, Book.author_id == Author.id)
                column = Author.name
            else:
                column = getattr(Book, field)
            query = query.order_by(column.desc() if args['sort'].startswith('-') else column)
        return query.all()

    @books_ns.expect(book_create_model)
    @books_ns.marshal_with(book_model, code=201)
    def post(self):
        data = {k: v for k, v in books_ns.payload.items() if k in ('title', 'year', 'author_id')}
        book = Book(**data)
        db.session.add(book)
        db.session.commit()
        return book, 201

@books_ns.route('/<int:id>')
class BookDetail(Resource):
    @books_ns.marshal_with(book_model)
    def get(self, id):
        return Book.query.filter_by(id=id, is_deleted=False).first_or_404(description="Книга не найдена")

    @books_ns.expect(book_create_model)
    @books_ns.marshal_with(book_model)
    def put(self, id):
        book = Book.query.filter_by(id=id, is_deleted=False).first_or_404(description="Книга не найдена")
        data = {k: v for k, v in books_ns.payload.items() if k in ('title', 'year', 'author_id')}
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
        book = Book.query.filter_by(id=id, is_deleted=False).first_or_404(description="Книга не найдена")
        book.is_deleted = True
        db.session.commit()
        return {'message': 'Книга перемещена в архив (soft delete)', 'id': id}, 200

authors_ns = Namespace('authors', description='Авторы')
api.add_namespace(authors_ns)

@books_ns.route('/<int:id>/restore')
class BookRestore(Resource):
    @books_ns.response(200, 'Книга восстановлена')
    @books_ns.marshal_with(book_model)
    def post(self, id):
        book = Book.query.filter_by(id=id, is_deleted=True).first_or_404(
            description="Книга не найдена в архиве"
        )
        book.is_deleted = False
        db.session.commit()
        return book

authors_parser = authors_ns.parser()
authors_parser.add_argument('include_deleted', type=bool, location='args', default=False)

@authors_ns.route('/')
class AuthorList(Resource):
    @authors_ns.marshal_list_with(author_model)
    def get(self):
        return Author.query.filter_by(is_deleted=False).order_by(Author.name).all()

    @authors_ns.expect(author_model)
    @authors_ns.marshal_with(author_model, code=201)
    def post(self):
        data = {k: v for k, v in authors_ns.payload.items() if k == 'name'}
        author = Author(**data)
        db.session.add(author)
        db.session.commit()
        return author, 201

    @authors_ns.marshal_list_with(author_model)
    @authors_ns.expect(authors_parser)
    def get(self):
        args = authors_parser.parse_args()
        query = Author.query
        if not args.get('include_deleted'):
            query = query.filter(Author.is_deleted == False)
        return query.order_by(Author.name).all()

@authors_ns.route('/<int:id>')
class AuthorDetail(Resource):
    @authors_ns.marshal_with(author_model)
    def get(self, id):
        return Author.query.filter_by(id=id, is_deleted=False).first_or_404(description="Автор не найден")

    @authors_ns.expect(author_model)
    @authors_ns.marshal_with(author_model)
    def put(self, id):
        author = Author.query.filter_by(id=id, is_deleted=False).first_or_404(description="Автор не найден")
        if 'name' in authors_ns.payload:
            author.name = authors_ns.payload['name']
            db.session.commit()
        return author

    @authors_ns.response(200, 'Автор удалён')
    def delete(self, id):
        confirm = request.args.get('confirm', '').lower() in ('true', '1', 'yes')
        if not confirm:
            return {'message': 'Для удаления необходимо подтверждение: ?confirm=true'}, 400
        author = Author.query.filter_by(id=id, is_deleted=False).first_or_404(description="Автор не найден")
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
        author = Author.query.filter_by(id=id, is_deleted=True).first_or_404(
            description="Автор не найден в архиве"
        )
        author.is_deleted = False
        db.session.commit()
        return author