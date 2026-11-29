from flask_restx import Api, Resource, Namespace, fields
from .models import db, Author, Book

api = Api(
    title='Library API',
    version='1.0',
    doc='/swagger',  # Swagger UI здесь
)

ns = Namespace('books', description='Книги')
api.add_namespace(ns)

# DTO (вместо Marshmallow)
book_model = ns.model('Book', {
    'id': fields.Integer(readonly=True),
    'title': fields.String(required=True),
    'year': fields.Integer,
    'author_id': fields.Integer(required=True),
})

author_model = ns.model('Author', {
    'id': fields.Integer(readonly=True),
    'name': fields.String(required=True),
})

parser = ns.parser()
parser.add_argument('q', type=str, location='args')
parser.add_argument('sort', choices=('title', '-year'), location='args')

@ns.route('/')
class BookList(Resource):
    @ns.marshal_list_with(book_model)
    @ns.expect(parser)
    def get(self):
        args = parser.parse_args()
        query = Book.query
        if args['q']:
            query = query.filter(Book.title.ilike(f"%{args['q']}%"))
        if args['sort']:
            field = args['sort'].lstrip('-')
            column = getattr(Book, field)
            query = query.order_by(column.desc() if args['sort'].startswith('-') else column)
        return query.all()

    @ns.expect(book_model)
    @ns.marshal_with(book_model, code=201)
    def post(self):
        data = {k: v for k, v in ns.payload.items() if k in ('title', 'year', 'author_id')}
        book = Book(**data)
        db.session.add(book)
        db.session.commit()
        return book, 201