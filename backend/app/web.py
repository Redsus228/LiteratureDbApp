from flask import Blueprint, render_template, request
from .models import Book

web_bp = Blueprint('web', __name__, template_folder='templates')

@web_bp.route('/')
def index():
    q = request.args.get('q', '')
    sort = request.args.get('sort', 'title')
    query = Book.query
    if q:
        query = query.filter(Book.title.ilike(f"%{q}%"))
    ALLOWED_SORT = {'title', 'year', 'id'}
    field = sort.lstrip('-')
    if field not in ALLOWED_SORT:
        sort, field = 'title', 'title'
    column = getattr(Book, field)
    query = query.order_by(column.desc() if sort.startswith('-') else column)
    books = query.all()
    return render_template('books.html', books=books, q=q, sort=sort)